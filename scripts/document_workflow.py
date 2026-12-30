"""Local document adapters. Blood is the authoritative exact-edit planner.
No external network. PDF redaction is explicit region removal, not automatic PII discovery.
"""
import argparse, io, json, os, pathlib, subprocess, sys, tempfile, zipfile
from lxml import etree
from PIL import Image, ImageDraw
import fitz

MAX=16*1024*1024
W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
def read(path):
    p=pathlib.Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size>MAX: raise ValueError("invalid/oversized input")
    return p.read_bytes()

def write_new(path, data):
    p=pathlib.Path(path)
    with p.open("xb") as f: f.write(data)

def blood(binary, payload):
    with tempfile.TemporaryDirectory() as t:
        p=pathlib.Path(t)/"input.json";p.write_text(json.dumps(payload,ensure_ascii=False))
        return json.loads(subprocess.check_output([binary,"pro",str(p)],timeout=30))

def xml_parser(): return etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
def load_docx(raw):
    z=zipfile.ZipFile(io.BytesIO(raw))
    infos=z.infolist()
    if len(infos)>1024 or sum(i.file_size for i in infos)>64*1024*1024 or len({i.filename for i in infos})!=len(infos):
        raise ValueError("invalid or oversized DOCX archive")
    if any(i.filename.lower().startswith("_xmlsignatures/") for i in infos):
        raise ValueError("digitally signed package cannot be edited")
    data=z.read("word/document.xml")
    if b"<!DOCTYPE" in data.upper():raise ValueError("DTD refused")
    root=etree.fromstring(data,parser=xml_parser())
    if root.tag!=W+"document" or any(root.iter(W+"ins")) or any(root.iter(W+"del")) or any(root.iter(W+"moveFrom")) or any(root.iter(W+"moveTo")):
        raise ValueError("tracked changes or unsupported root")
    return z,root

def inventory(root):
    rows=[]
    for i,p in enumerate(root.iter(W+"p")):
        nodes=list(p.iter(W+"t"))
        rows.append({"id":str(i+1),"text":"".join(n.text or "" for n in nodes)})
    if len(rows)>1024:raise ValueError("too many paragraphs")
    return rows

def edit_docx(binary,source,edits,output):
    raw=read(source)
    z,root=load_docx(raw)
    before=inventory(root)
    report=blood(binary,{"paragraphs":before,"edits":edits})
    if report.get("status")!="approved_edit_plan":raise ValueError("Blood rejected edit plan")
    proposed={r["id"]:r["text"] for r in report["paragraphs"]}
    paragraphs=list(root.iter(W+"p"))
    for edit in edits:
        p=paragraphs[int(edit["id"])-1]
        nodes=list(p.iter(W+"t"))
        # Refuse rich multi-run edits instead of distributing text across styles silently.
        if len(nodes)!=1 or nodes[0].getparent().tag!=W+"r" or nodes[0].getparent().getparent() is not p:
            raise ValueError("selected paragraph is not a single direct text run")
        run=nodes[0].getparent()
        if any(c.tag not in {W+"rPr",W+"t"} for c in run) or any(c.tag not in {W+"pPr",W+"r"} for c in p):
            raise ValueError("complex run refused")
        replacement=proposed[edit["id"]]
        if any(c in replacement for c in "\r\n\t"):raise ValueError("structural whitespace not supported")
        nodes[0].text=replacement
        nodes[0].set("{http://www.w3.org/XML/1998/namespace}space","preserve")
    if inventory(root)!=report["paragraphs"]:raise ValueError("edited XML differs from Blood plan")
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w") as dest:
        for info in z.infolist():
            data=etree.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True) if info.filename=="word/document.xml" else z.read(info.filename)
            dest.writestr(info,data)
    z.close()
    verify,check=load_docx(out.getvalue())
    assert inventory(check)==report["paragraphs"]
    verify.close()
    write_new(output,out.getvalue())
    return {"status":"edited","paragraphs":len(before),"edits":len(edits)}

def pages(raw):
    doc=fitz.open(stream=raw,filetype="pdf")
    if doc.needs_pass or not 1<=len(doc)<=50:raise ValueError("encrypted or oversized PDF")
    return doc

def render(page,dpi=144):
    scale=dpi/72
    if page.rect.width*page.rect.height*scale*scale>16_000_000:raise ValueError("page raster too large")
    pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,alpha=False)
    return Image.frombytes("RGB",(pix.width,pix.height),pix.samples)

def ocr_pdf(source):
    with pages(read(source)) as doc, tempfile.TemporaryDirectory() as t:
        out=[]
        for i,page in enumerate(doc):
            img=render(page,216); p=pathlib.Path(t)/"page.png";img.save(p)
            text=subprocess.check_output(["tesseract",str(p),"stdout","-l","eng"],timeout=30,stderr=subprocess.PIPE).decode()
            out.append({"page":i+1,"text":text,"method":"ocr_unverified"})
        return {"pages":out}

def redact_pdf(source,regions,output):
    # Coordinates are display-page points (after rotation); reviewer supplies all occurrences.
    import math
    if not isinstance(regions,list) or not 1<=len(regions)<=256:raise ValueError("expected explicit regions")
    with pages(read(source)) as doc,fitz.open() as dest:
        for r in regions:
            if type(r.get("page")) is not int or not 1<=r["page"]<=len(doc) or len(r.get("rect",[]))!=4 or not all(type(x) in (int,float) and math.isfinite(x) for x in r["rect"]):raise ValueError("invalid region")
        for i,page in enumerate(doc):
            img=render(page); draw=ImageDraw.Draw(img)
            for r in regions:
                if r["page"]!=i+1:continue
                x0,y0,x1,y1=r["rect"]
                if not 0<=x0<x1<=page.rect.width or not 0<=y0<y1<=page.rect.height:raise ValueError("region outside page")
                rect=(math.floor(x0*img.width/page.rect.width),math.floor(y0*img.height/page.rect.height),math.ceil(x1*img.width/page.rect.width)-1,math.ceil(y1*img.height/page.rect.height)-1)
                draw.rectangle(rect,fill=(0,0,0))
                if img.crop((rect[0],rect[1],rect[2]+1,rect[3]+1)).getextrema()!=((0,0),(0,0),(0,0)):raise ValueError("pixel verification failed")
            stream=io.BytesIO();img.save(stream,format="PNG")
            new=dest.new_page(width=page.rect.width,height=page.rect.height)
            new.insert_image(new.rect,stream=stream.getvalue())
        data=dest.tobytes(garbage=4,deflate=True)
    with fitz.open(stream=data,filetype="pdf") as check:
        if any(p.get_text().strip() or len(p.get_images())!=1 for p in check) or check.embfile_count()!=0 or any(p.get_links() for p in check):raise ValueError("unexpected output content")
    write_new(output,data)
    return {"status":"rasterized_regions_removed","regions":len(regions),"review_required":True}

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("inventory");q.add_argument("source")
    q=sub.add_parser("edit");q.add_argument("binary");q.add_argument("source");q.add_argument("edits");q.add_argument("output")
    q=sub.add_parser("ocr");q.add_argument("source")
    q=sub.add_parser("redact-regions");q.add_argument("source");q.add_argument("regions");q.add_argument("output")
    a=p.parse_args()
    if a.cmd=="inventory":
        z,root=load_docx(read(a.source));r=inventory(root);z.close()
    elif a.cmd=="edit":r=edit_docx(a.binary,a.source,json.loads(read(a.edits)),a.output)
    elif a.cmd=="ocr":r=ocr_pdf(a.source)
    else:r=redact_pdf(a.source,json.loads(read(a.regions)),a.output)
    print(json.dumps(r,ensure_ascii=False))
if __name__=="__main__":main()

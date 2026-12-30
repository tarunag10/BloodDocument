import io,pathlib,sys,tempfile,zipfile
import fitz
from PIL import Image
from document_workflow import edit_docx, inventory,load_docx,ocr_pdf,redact_pdf
binary=str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as tmp:
    p=pathlib.Path(tmp)
    src=p/"original.docx";out=p/"edited.docx"
    with zipfile.ZipFile(src,"w") as z:
        z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Price 100</w:t></w:r></w:p><w:p><w:r><w:t>Other</w:t></w:r></w:p></w:body></w:document>')
        z.writestr("word/styles.xml","synthetic style")
    edit_docx(binary,src,[{"id":"1","expected":"Price 100","replacement":"Price 125"}],out)
    with zipfile.ZipFile(out) as z:
        assert z.read("word/styles.xml")==b"synthetic style"
        assert b"<w:b/>" in z.read("word/document.xml")
    z,xml=load_docx(out.read_bytes());assert inventory(xml)[0]["text"]=="Price 125";z.close()
    try:edit_docx(binary,src,[{"id":"1","expected":"wrong","replacement":"new"}],p/"blocked.docx")
    except ValueError:pass
    else:raise AssertionError("stale patch accepted")
    assert not (p/"blocked.docx").exists()
    with fitz.open() as d:
        page=d.new_page(width=400,height=200);page.insert_text((20,50),"SECRET ALPHA",fontsize=22);page.insert_text((20,150),"PUBLIC BETA",fontsize=22);d.save(p/"plain.pdf")
    ocr=ocr_pdf(p/"plain.pdf")
    assert "PUBLIC" in ocr["pages"][0]["text"],ocr
    redact_pdf(p/"plain.pdf",[{"page":1,"rect":[10,20,250,70]}],p/"redacted.pdf")
    with fitz.open(p/"redacted.pdf") as d:
        assert not d[0].get_text().strip()
        pix=d[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)
        img=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
        assert img.getpixel((100,70))==(0,0,0)
    redacted=ocr_pdf(p/"redacted.pdf")["pages"][0]["text"]
    assert "SECRET" not in redacted and "PUBLIC" in redacted,redacted
    try:redact_pdf(p/"plain.pdf",[{"page":1,"rect":[0,0,1000,70]}],p/"bad.pdf")
    except ValueError:pass
    else:raise AssertionError("bad rectangle accepted")
print("DOCX formatting-preserving supported edit, stale edit rejection, OCR, raster redaction, retained visible content and bounds passed")

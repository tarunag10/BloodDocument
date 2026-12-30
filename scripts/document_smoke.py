"""Synthetic full CLI tests using standard-library fixture creation only."""
import json, pathlib, subprocess, sys, tempfile, zipfile
binary = str(pathlib.Path(sys.argv[1]).resolve())
def call(*args, good=True):
    result=subprocess.run([binary,*map(str,args)],capture_output=True,timeout=30)
    assert (result.returncode==0)==good,(result.returncode,result.stderr)
    return result.stdout
def pdf(text):
    # Minimal valid PDF structure, conventional Helvetica ASCII glyphs.
    stream=f"BT /F1 12 Tf 30 150 Td ({text}) Tj ET".encode()
    records=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",f"<< /Length {len(stream)} >>\nstream\n".encode()+stream+b"\nendstream"]
    output=b"%PDF-1.4\n"; offsets=[0]
    for i,r in enumerate(records,1):
        offsets.append(len(output));output+=f"{i} 0 obj\n".encode()+r+b"\nendobj\n"
    start=len(output);output+=f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    for offset in offsets[1:]:output+=f"{offset:010d} 00000 n \n".encode()
    output+=f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    return output
with tempfile.TemporaryDirectory() as directory:
    t=pathlib.Path(directory)
    (t/"test.txt").write_text("Agreement α")
    assert json.loads(call("extract","txt",t/"test.txt"))["text"]=="Agreement α"
    docx=t/"test.docx"
    with zipfile.ZipFile(docx,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Sale &amp; purchase</w:t></w:r></w:p></w:body></w:document>')
    assert json.loads(call("extract","docx",docx))["text"]=="Sale & purchase\n"
    p1=t/"a.pdf"; p2=t/"b.pdf"; merged=t/"merged.pdf"
    p1.write_bytes(pdf("First page"));p2.write_bytes(pdf("Second page"))
    assert "First page" in json.loads(call("extract","pdf",p1))["text"]
    merged.write_bytes(call("bundle",p1,p2))
    result=json.loads(call("extract","pdf",merged))["text"]
    assert "First page" in result and "Second page" in result,result
    (t/"redact.json").write_text(json.dumps({"text":"Alice is the buyer","literals":["Alice"]}))
    report=json.loads(call("redact",t/"redact.json"))
    assert report["verified_literal_removal"] and "Alice" not in report["text"]
    call("extract","pdf",t/"test.txt",good=False)
print("TXT, DOCX, PDF extraction, PDF bundling and standalone redaction passed")

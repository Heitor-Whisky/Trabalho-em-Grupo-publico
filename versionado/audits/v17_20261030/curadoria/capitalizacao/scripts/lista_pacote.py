"""List the members of a stored package (outer and inner zip). Run with -I -X utf8. Only reads."""
import sys, io, zipfile
p=sys.argv[1]
z=zipfile.ZipFile(p)
for i in z.infolist():
    print(i.filename,i.file_size)
    if i.filename.lower().endswith((".itr",".dfp",".fre",".zip",".fca")):
        try:
            y=zipfile.ZipFile(io.BytesIO(z.read(i.filename)))
            for j in y.infolist(): print("   ",j.filename,j.file_size)
        except Exception as e: print("   nao e zip",e)

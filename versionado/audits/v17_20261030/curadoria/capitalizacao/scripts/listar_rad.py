"""List ITR/DFP deliveries of a company in the RAD (JSON listing only, no package): listar_rad.py cd_cvm tipo [ano_de] [ano_ate]."""
import sys
from marketdata.sources.cvm.rad_versions import RadClient
cd,tipo=sys.argv[1:3]; a=sys.argv[3] if len(sys.argv)>3 else "0"; b=sys.argv[4] if len(sys.argv)>4 else "9"
c=RadClient(min_interval=1.5)
rows=c.list_documents(cd,tipo); c.close()
for r in sorted(rows,key=lambda r:(r["reference_date"],r["version"])):
    if a<=r["reference_date"]<=b+"-99": print(r["reference_date"],r["document_type"],"v",r["version"],r["sequence"],r["delivered_at"],r["status"],r["presentation"])

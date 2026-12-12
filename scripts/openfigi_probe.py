"""Anonymous OpenFIGI pilot using public examples only."""
import json
from urllib.request import Request, urlopen

ISINS=["DE0007030009","DE0006231004","US0378331005","IE00BK5BQT80","DE000A0S9GB0"]
FIELDS=("figi","name","ticker","exchCode","securityType","securityType2","marketSector","shareClassFIGI","compositeFIGI")

def main():
    jobs=[{"idType":"ID_ISIN","idValue":isin} for isin in ISINS]
    request=Request("https://api.openfigi.com/v3/mapping",data=json.dumps(jobs).encode(),headers={"Content-Type":"application/json","Accept":"application/json"},method="POST")
    with urlopen(request,timeout=45) as response:
        raw=response.read(5000001)
    if len(raw)>5000000:
        raise ValueError("Response too large")
    result=json.loads(raw)
    if not isinstance(result,list) or len(result)!=len(jobs):
        raise ValueError("Unexpected response structure")
    for isin,item in zip(ISINS,result):
        rows=item.get("data",[])
        types=sorted({str(r.get("securityType2")) for r in rows})
        print("OpenFIGI sample: "+json.dumps({"isin":isin,"count":len(rows),"types":types,"examples":[{k:r.get(k) for k in FIELDS} for r in rows[:3]],"warning":item.get("warning"),"error":item.get("error")},ensure_ascii=False))

if __name__=="__main__":
    main()

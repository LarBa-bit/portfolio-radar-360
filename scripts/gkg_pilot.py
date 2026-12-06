"""Manual GKG archive pilot; aggregate diagnostics only."""
import io,json,re,zipfile,signal,time
from urllib.request import Request,build_opener,HTTPRedirectHandler
from datetime import datetime,timezone,timedelta
from urllib.error import HTTPError
from collections import Counter

HOST="https://data.gdeltproject.org/gdeltv2/"
COMPANIES=("Siemens","SAP","ASML","ABB","Schneider Electric","Vestas","NVIDIA","Broadcom","Palo Alto Networks","Rocket Lab","WiseTech Global","Lynas Rare Earths")
LIMIT=10_000_000
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def fetch(url,limit):
    with build_opener(NoRedirect()).open(Request(url,headers={"User-Agent":"PortfolioRadar360 research pilot"}),timeout=20) as r:
        data=r.read(limit+1)
    if len(data)>limit: raise ValueError("Download limit")
    return data
def archive_url(manifest):
    for line in manifest.splitlines():
        fields=line.split()
        if len(fields)!=3: continue
        m=re.fullmatch(r"https?://data\.gdeltproject\.org/gdeltv2/(\d{14}\.gkg\.csv\.zip)",fields[2])
        if m:
            size=int(fields[0])
            if not 0<size<=LIMIT: raise ValueError("Archive exceeds limit")
            return HOST+m.group(1)
    raise ValueError("No GKG archive")
def previous_archive(url):
    stamp=url.rsplit("/",1)[1].split(".")[0]
    previous=datetime.strptime(stamp,"%Y%m%d%H%M%S")-timedelta(minutes=15)
    return HOST+previous.strftime("%Y%m%d%H%M%S")+".gkg.csv.zip"
def download_archive(url,fetcher=fetch):
    try:
        return url,fetcher(url,LIMIT)
    except HTTPError as exc:
        if exc.code!=404: raise
        # Do not retry if the failed response could have consumed the budget.
        exc.close()
        previous=previous_archive(url)
        print("GKG archive unavailable (404); trying previous interval: "+previous,flush=True)
        return previous,fetcher(previous,LIMIT)
def analyze(raw):
    counts=Counter()
    total=0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=z.infolist()
        if len(files)!=1 or files[0].file_size>100_000_000 or not files[0].filename.endswith(".gkg.csv"): raise ValueError("Unexpected archive")
        with z.open(files[0]) as stream:
            for line in stream:
                fields=line.decode("utf-8",errors="replace").rstrip("\r\n").split("\t")
                if len(fields)<15: continue
                total+=1
                names={n.strip().casefold() for n in fields[13].split(";")}
                for name in COMPANIES:
                    if name.casefold() in names: counts[name]+=1
    return {"rows":total,"organization_matches":dict(counts),"matched_companies":len(counts)}
def main():
    start=time.monotonic()
    def expired(*args): raise TimeoutError("Pilot budget")
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(65)
    result={"status":"unavailable","attribution":"The GDELT Project","attribution_url":"https://www.gdeltproject.org/"}
    try:
        result["stage"]="manifest"
        url=archive_url(fetch(HOST+"lastupdate.txt",16000).decode("ascii"))
        result["stage"]="archive"
        result["requested_archive"]=url
        url,raw=download_archive(url)
        result["stage"]="analysis"
        result.update(analyze(raw),status="ok",archive=url,compressed_bytes=len(raw),stage="complete")
    except Exception as exc:
        result.update(error=type(exc).__name__)
        if hasattr(exc,"code"): result["http_status"]=exc.code
    finally: signal.alarm(0)
    result["seconds"]=round(time.monotonic()-start,2)
    print("GKG pilot: "+json.dumps(result))
if __name__=="__main__": main()

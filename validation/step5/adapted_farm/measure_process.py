"""Fresh-process wall time and Linux maximum child RSS, not aggregate tree RSS."""
import json,resource,subprocess,sys,time
start=time.monotonic()
r=subprocess.run(sys.argv[2:])
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
with open(sys.argv[1],'w') as f:
    json.dump({'elapsed_seconds':time.monotonic()-start,'exit_code':r.returncode,
        'maximum_child_RSS_KiB':usage.ru_maxrss,
        'memory_scope':'Linux maximum child resident set; not simultaneous aggregate process-tree memory'},f,indent=2)
sys.exit(r.returncode)

from concurrent.futures import ThreadPoolExecutor
from app.shared.flow import command,claim,acknowledge
from app.core.local import connect
import os
assert os.environ["DP_DATABASE"]=="dp_test"
m="MBG-DEMO"
assert command("guest",m,"list")[0]==404
assert command("editor","OTHER","list")[0]==404
assert command("editor",m,"export")[0]==403
key=command("editor",m,"submit")[1]["id"]
assert command("editor",m,"approve",key,1)[0]==403
with ThreadPoolExecutor(2) as pool:
    assert sorted(pool.map(lambda _: command("reviewer",m,"approve",key,1)[0],range(2)))==[200,409]
assert command("publisher",m,"publish",key,2)[0]==200
assert command("publisher",m,"publish",key,2)[0]==409
first, second=claim(),claim()
assert first[1]!=second[1] and claim() is None
assert acknowledge(first)==1 and acknowledge(first)==0
with connect() as con:
    con.execute("UPDATE dp.delivery SET lease_until=now()-interval '1 second' WHERE lease_id=%s",(second[2],))
again=claim()
assert again[:2]==second[:2] and again[2]!=second[2]
assert acknowledge(second)==0 and acknowledge(again)==1 and claim() is None
print("PASS access, separation, concurrent decisions, outbox, lease recovery")

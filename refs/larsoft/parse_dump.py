"""Parse a task's DumpSimPhotons text (gzip) into per-photon arrays: event index (order processed), OpChannel,
t (ns), E (eV; SimPhotons hold MeV), reflected flag (photonhitconverter's "Reflected" collection, E <= 6.19 eV)."""

import gzip
import re
import sys

import numpy as np

hdr_re = re.compile(r"Event (.*?) : data product '([^']*)' contains")
ch_re = re.compile(r"channel=(\d+) has")
ph_re = re.compile(r"E=(\S+) t=(\S+)")


def parse(path):
    ev, ch, t, e, refl, ids = [], [], [], [], [], []
    cur_ev = cur_ref = cur_ch = None
    with gzip.open(path, "rt") as f:
        for line in f:
            m = hdr_re.search(line)
            if m:
                if m.group(1) not in ids:
                    ids.append(m.group(1))
                cur_ev, cur_ref = ids.index(m.group(1)), "Reflected" in m.group(2)
                continue
            m = ch_re.search(line)
            if m:
                cur_ch = int(m.group(1))
            for m in ph_re.finditer(line):
                ev.append(cur_ev)
                ch.append(cur_ch)
                t.append(float(m.group(2)))
                e.append(float(m.group(1)) * 1e6)
                refl.append(cur_ref)
    return dict(
        event=np.array(ev, np.int32),
        event_ids=np.array(ids),
        channel=np.array(ch, np.int32),
        t=np.array(t, np.float64),
        E=np.array(e, np.float64),
        reflected=np.array(refl, bool),
    )


if __name__ == "__main__":
    d = parse(sys.argv[1])
    np.savez_compressed(sys.argv[2], **d)
    print(len(d["t"]), "photons", len(d["event_ids"]), "events", list(d["event_ids"][:2]))

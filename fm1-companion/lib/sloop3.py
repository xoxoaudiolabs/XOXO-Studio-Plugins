"""SLOOP 3 (isod89/sloop3-fm1): which version an FM-1 runs, by its own editor protocol. SLOOP 3 was written anew,
not from SLOOP 2: its frames aren't SLOOP 2's (F0 7D 46 4C), it doesn't answer M-VAVE's handshake, and its USB name
is "FM-1 SLOOP 3" (a Mac may keep showing the old "Felucca"). From its source at v3.4.4-beta (app/edproto.h,
app/edproto.c, fw/main.c), not tried on an FM-1 running it here.

  a frame     F0 7D 53 33 <cmd> <its bytes packed 8 to 7, least significant bit first> F7   (7D 53 33: "S3")
  1 INFO      -> protocol (1; 2 from 3.1.5), tracks, values a sound, project, projects used (u16), your sounds used
                 (u32), the version ("3.4.4", no name in front), 0

Only INFO is asked here: the library doesn't back up, restore or write to SLOOP 3 (its files use other commands:
READ, WBEGIN, WDATA, WEND), so nothing is written to an FM-1 running it."""
import queue
import time

HDR = (0x7D, 0x53, 0x33)
INFO = 1


def frame(cmd, raw=b""):
    """a request: the SysEx data (no F0 / F7) of cmd and its bytes, packed 8 to 7 as SLOOP 3's ed_frame packs"""
    out, acc, bits = [*HDR, cmd & 0x7F], 0, 0
    for b in bytes(raw):
        acc |= b << bits
        bits += 8
        while bits >= 7:
            out.append(acc & 0x7F)
            acc >>= 7
            bits -= 7
    if bits:
        out.append(acc & 0x7F)
    return out


def parse(data):
    """a SysEx's data (no F0 / F7) -> (cmd, its bytes unpacked), or None if it isn't SLOOP 3's"""
    data = list(data)
    if len(data) < 4 or tuple(data[:3]) != HDR or any(b > 0x7F for b in data):
        return None
    out, acc, bits = bytearray(), 0, 0
    for b in data[4:]:
        acc |= b << bits
        bits += 7
        if bits >= 8:
            out.append(acc & 0xFF)
            acc >>= 8
            bits -= 8
    return data[3], bytes(out)


def parse_info(raw):
    """INFO's bytes -> {"proto", "ntrk", "nparam", "project", "used", "sounds", "version"}, or None if too short"""
    if len(raw) < 11:
        return None
    version = raw[10:].split(b"\0")[0].decode("ascii", "replace").strip()
    return {"proto": raw[0], "ntrk": raw[1], "nparam": raw[2], "project": raw[3], "used": raw[4] | raw[5] << 8,
            "sounds": int.from_bytes(raw[6:10], "little"), "version": version}


def info(link, tries=3, timeout=1.0):
    """SLOOP 3's INFO on link (sloop.Link: SLOOP 3's frames land in its raw queue), or None if it doesn't answer
    (not SLOOP 3; or the first frame on a port just opened was lost: hence tries)"""
    for _ in range(tries):
        while not link.raw.empty():
            link.raw.get_nowait()
        link.out.send(link.mido.Message("sysex", data=frame(INFO)))
        end = time.monotonic() + timeout * link.time_scale
        while (left := end - time.monotonic()) > 0:
            try:
                got = parse(link.raw.get(timeout=left))
            except queue.Empty:
                break
            if got and got[0] == INFO:
                found = parse_info(got[1])
                if found and found["version"]:
                    return found
    return None


def firmware(found):
    """what the library calls it: "SLOOP3 3.4.4" (sloop.family: "sloop3", which nothing is written to)"""
    return f"SLOOP3 {found['version']}"


def label(found):
    """HOME's few words: "SLOOP 3.4.4" """
    return f"SLOOP {found['version']}"

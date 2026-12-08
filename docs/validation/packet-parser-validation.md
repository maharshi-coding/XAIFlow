# Packet Parser — Independent Validation Report

The XAIFlow Net packet engine is a custom dependency-free pcap/pcapng parser. This report
records its independent validation against **TShark** (the Wireshark CLI, the reference
implementation) using a **real capture** taken on a live interface — not data produced by
our own packet builder.

- **Reference tool:** TShark 4.x / Wireshark (installed in WSL2 Ubuntu-24.04).
- **Capture:** `backend/tests/fixtures/real_capture.pcap` — captured with
  `tshark -i <iface>` while generating ICMP (ping 8.8.8.8), a direct DNS query to 8.8.8.8,
  and an HTTP GET to example.com. 20 packets, 3.7 KB.
- **Regression test:** `backend/tests/test_net_parser_validation.py` (asserts the
  TShark-reported values on every run).
- **Date:** 2026-12-07.

## Side-by-side results

| Frame(s) | TShark reference | XAIFlow Net parser | Match |
| --- | --- | --- | --- |
| Packet count | 20 | 20 | ✅ |
| 1–6 | ICMP, 172.30.27.23 ↔ 8.8.8.8 | ICMP, same src/dst | ✅ |
| 7 | DNS, UDP 54032 → 53, to 8.8.8.8 | DNS, 54032 → 53 | ✅ |
| 8 | DNS, UDP 53 → 54032 | DNS, 53 → 54032 | ✅ |
| 9 | TCP `0x0002` (SYN) → :80 | TCP SYN, dst 80 | ✅ |
| 10 | TCP `0x0012` (SYN, ACK) | TCP SYN+ACK | ✅ |
| 11 | TCP `0x0010` (ACK) | TCP ACK | ✅ |
| 12 | HTTP (`0x0018` PSH, ACK) | HTTP, PSH+ACK | ✅ |
| Protocol mix | ICMP 6, DNS 2, TCP, HTTP | ICMP 6, DNS 2, TCP 10, HTTP 2 | ✅ |

Addresses, ports, TCP flag bytes, protocol identification, DNS/ICMP detection, and total
packet count all match the reference decode exactly.

## Edge cases covered by automated tests

`backend/tests/test_net_parse.py` exercises, with independently known expected values:

- pcap vs pcapng auto-detection; both byte orders; microsecond and nanosecond timestamps.
- pcapng SHB/IDB/EPB/SPB blocks, per-interface link type and timestamp resolution.
- TCP three-way handshake flag decoding; DNS question parsing; ICMP echo; ARP request/reply.
- Truncated final record (stops cleanly, no crash); non-capture/garbage input (rejected).
- Malformed/short frames degrade to a `Malformed`/`Raw` layer instead of raising.
- VLAN-tagged Ethernet (802.1Q) ethertype unwrapping.
- Unsupported link-layer types are labelled `Unsupported link`, **not** silently treated as
  Ethernet.

## Known limitations

| Area | Status | Note |
| --- | --- | --- |
| IPv6 extension-header chains | Partial | Base IPv6 + common next-headers decoded; long extension-header chains are summarised, not fully walked. |
| IPv4 fragmentation reassembly | Not implemented | Fragments are decoded individually with DF/MF/offset fields exposed; cross-fragment payload reassembly is out of scope. |
| TCP sequence-number wraparound | Not tracked | Absolute sequence numbers are reported as observed; 32-bit wrap is not specially handled (does not affect flag/port/handshake decoding). |
| TCP options | Summarised | Header length is decoded; individual option TLVs are not itemised. |
| Encrypted payloads (TLS) | By design | Only clear-text handshake metadata (type, version, SNI) is read; payloads are never decrypted. |

These limitations are reflected in `docs/XAIFLOW_NET_ACCEPTANCE.md` and do not affect the
validated fields above.

## Reproduce

```bash
# Independent comparison test (reads the committed real capture)
.venv/Scripts/python.exe -m pytest backend/tests/test_net_parser_validation.py -q

# Re-capture a fresh reference file in WSL2 and compare manually
wsl -- tshark -i <iface> -w /tmp/c.pcap -a duration:8    # generate ICMP/DNS/HTTP meanwhile
wsl -- tshark -r /tmp/c.pcap -T fields -e frame.number -e ip.src -e _ws.col.Protocol -e tcp.flags
```

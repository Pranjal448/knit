"""How the devices talk: frames of [length: 4 bytes][kind: 1 byte][content]. Kind 0 is JSON, kind 1 is data. Always inside TLS, or on this computer only."""
import asyncio, json, struct
LIMIT = 16 << 20
class Line:
    """One connection."""
    def __init__(self, reader, writer, first=b''): self.r, self.w, self.first = reader, writer, first; self.shut = False
    async def get(self):
        """(kind, content), or None at the end."""
        try: n, k = struct.unpack('>IB', self.first + await self.r.readexactly(5 - len(self.first))); self.first = b''
        except (asyncio.IncompleteReadError, ConnectionError, OSError): return None
        if n > LIMIT or k > 1: return None
        try: d = await self.r.readexactly(n)
        except (asyncio.IncompleteReadError, ConnectionError, OSError): return None
        if k: return 1, d
        try: return 0, json.loads(d)
        except ValueError: return None
    def put(self, x):
        """Sends without waiting; dictionaries and lists as JSON."""
        if self.shut or self.w.is_closing(): return
        k = 0 if isinstance(x, (dict, list)) else 1; d = json.dumps(x, ensure_ascii=False, separators=(',', ':')).encode() if k == 0 else x
        try: self.w.write(struct.pack('>IB', len(d), k)); self.w.write(d)
        except (ConnectionError, RuntimeError, OSError): self.close()
    async def send(self, x):
        self.put(x)
        try: await self.w.drain()
        except (ConnectionError, OSError): self.close()
    def waiting(self): return self.w.transport.get_write_buffer_size()
    def close(self):
        if not self.shut:
            self.shut = True
            try: self.w.close()
            except (ConnectionError, RuntimeError, OSError): pass

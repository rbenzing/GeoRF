"""Privacy-first civilian telemetry context. Use only inside authenticated TLS.
No claim of physical presence; no location-dependent waveform or crypto keys.
"""
from dataclasses import dataclass
import math, struct

# Version, flags, resolution, H3 ID, UTC minute, uncertainty bucket (metres).
_HEADER=struct.Struct('>4sBBQQI')
_MAGIC=b'GP31'
MAX_RESOLUTION=5
MAX_PAYLOAD=16000

def _h3():
    try: import h3
    except ImportError as e: raise RuntimeError('Install georf-pq[geo] for H3 support') from e
    return h3

def _int(value,lo,hi,name):
    if type(value) is not int or not lo<=value<=hi: raise ValueError(name)
    return value

@dataclass(frozen=True)
class Context:
    cell: str | None = None
    minute: int | None = None
    uncertainty_m: int | None = None

    @classmethod
    def from_fix(cls, latitude, longitude, uncertainty_m, utc_seconds, *, resolution=4, consent=False):
        if consent is not True: return cls()
        _int(resolution,0,MAX_RESOLUTION,'resolution')
        if any(type(x) not in (float,int) or not math.isfinite(x) for x in (latitude,longitude,uncertainty_m,utc_seconds)):
            raise ValueError('invalid fix')
        if not (-90<=latitude<=90 and -180<=longitude<=180 and 0<=uncertainty_m<=1_000_000 and 0<=utc_seconds<=253402300799):
            raise ValueError('fix outside supported bounds')
        # Round uncertainty upward; timestamps rounded down to minutes.
        return cls(_h3().latlng_to_cell(latitude,longitude,resolution),int(utc_seconds//60),max(100,100*math.ceil(uncertainty_m/100)))

    def _fields(self):
        if self.cell is None:
            if self.minute is not None or self.uncertainty_m is not None: raise ValueError('partial context')
            return 0,0,0,0,0
        h=_h3()
        if type(self.cell) is not str or len(self.cell)!=15 or self.cell!=self.cell.lower() or not h.is_valid_cell(self.cell): raise ValueError('invalid H3 cell')
        r=_int(h.get_resolution(self.cell),0,MAX_RESOLUTION,'resolution')
        minute=_int(self.minute,0,4223371679,'minute')
        uncertainty=_int(self.uncertainty_m,100,1_000_000,'uncertainty')
        if uncertainty%100: raise ValueError('noncanonical uncertainty')
        return 1,r,int(self.cell,16),minute,uncertainty

    def coarsen(self,resolution):
        flag,r,_,_,_=self._fields()
        if not flag: return self
        _int(resolution,0,r,'cannot increase precision')
        return Context(_h3().cell_to_parent(self.cell,resolution),self.minute,self.uncertainty_m)

    def fresh(self, now_minute, max_age=5, future_tolerance=1):
        _int(now_minute,0,4223371679,'now');_int(max_age,0,1440,'age');_int(future_tolerance,0,60,'future')
        self._fields()
        return self.minute is not None and -future_tolerance<=now_minute-self.minute<=max_age

def pack(payload, context=Context()):
    if type(payload) is not bytes or len(payload)>MAX_PAYLOAD or type(context) is not Context: raise ValueError('invalid telemetry')
    return _HEADER.pack(_MAGIC,*context._fields())+payload

def unpack(record):
    if type(record) is not bytes or not _HEADER.size<=len(record)<=_HEADER.size+MAX_PAYLOAD: raise ValueError('invalid record size')
    magic,f,r,c,t,u=_HEADER.unpack_from(record)
    if magic!=_MAGIC or f not in (0,1): raise ValueError('invalid record header')
    context=Context(format(c,'x'),t,u) if f else Context()
    if context._fields()!=(f,r,c,t,u): raise ValueError('noncanonical record')
    return context,record[_HEADER.size:]

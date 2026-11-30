"""CRC-protected binary host link; never replay RUN after a timeout."""
import binascii
import struct
import time
from common import ALGORITHMS,decode_lwc,request_words


def frame(magic, opcode, address, value):
    prefix=struct.pack('<BBHI',magic,opcode,address,value)
    return prefix+struct.pack('<H',binascii.crc_hqx(prefix,0xffff))


class Target:
    def __init__(self,port,name,timeout=5):
        import serial
        self.serial=serial.Serial(port,115200,timeout=timeout,write_timeout=timeout)
        self.name=name;self.alg=ALGORITHMS[name]
        time.sleep(.1);self.serial.reset_input_buffer()
        identity=self.command(4,0)
        if identity != 0x44530200 | self.alg.id:
            self.close();raise RuntimeError(f'Wrong bitstream/protocol: {identity:#x}')
        if self.command(4,6)!=10000000:raise RuntimeError('Unexpected target clock')

    def command(self,op,addr=0,value=0,reply=True):
        self.serial.write(frame(0xa5,op,addr,value));self.serial.flush()
        if not reply:return None
        raw=self.serial.read(10)
        if len(raw)!=10:raise TimeoutError('UART response incomplete; reset target before retrying')
        magic,status,echo,result,crc=struct.unpack('<BBHIH',raw)
        if magic!=0x5a or echo!=addr or crc!=binascii.crc_hqx(raw[:8],0xffff):
            raise RuntimeError('UART response framing/CRC/echo mismatch')
        if status:raise RuntimeError(f'FPGA command rejected, status={status}')
        return result

    def load(self,mode,record,ciphertext,tag):
        if self.command(4,1):raise RuntimeError('Target busy before load')
        payload=record['plaintext'] if mode=='enc' else ciphertext
        for i,w in enumerate(request_words(self.name,mode,record['key'],record['nonce'],record['ad'],payload,tag)):
            # ACK echoes every word so transport errors cannot silently relabel a trace.
            if self.command(1,i,w)!=w:raise RuntimeError('Load echo mismatch')

    def run(self,sequence):self.command(2,sequence&0xffff,reply=False)

    def result(self,mode,length,sequence):
        deadline=time.monotonic()+5
        while self.command(4,1):
            if time.monotonic()>deadline:raise TimeoutError('FPGA operation watchdog/status timeout')
        if self.command(4,4)!=(sequence&0xffff):raise RuntimeError('Run sequence mismatch')
        error=self.command(4,5)
        if error:raise RuntimeError(f'FPGA operation failed, error={error}')
        cycles=self.command(4,2);count=self.command(4,3)
        if not 1<=count<=128:raise RuntimeError('Invalid result length')
        if self.alg.block:
            words=[self.command(3,i) for i in range((length+3)//4)]
            data=b''.join(w.to_bytes(4,'little') for w in words)[:length]
            tag=b''.join(self.command(3,i).to_bytes(4,'little') for i in range(64,68))
        else:
            segments=decode_lwc([self.command(3,i) for i in range(count)])
            data=segments.get(5 if mode=='enc' else 4,b'');tag=segments.get(8,b'')
        init_cycles=self.command(4,7)
        if not init_cycles:raise RuntimeError("No initialization marker recorded")
        return data,tag,cycles,init_cycles

    def close(self):self.serial.close()

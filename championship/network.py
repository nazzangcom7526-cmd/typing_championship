"""Discover local IPv4 interfaces without an external network request."""
import ipaddress,json,os,socket,subprocess

def addresses():
    found=[]
    def add(value):
        try:
            ip=ipaddress.IPv4Address(value)
            if not (ip.is_loopback or ip.is_unspecified or ip.is_link_local or ip.is_multicast) and str(ip) not in found:
                found.append(str(ip))
        except (ValueError,TypeError):pass
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect(('192.0.2.1',9));add(sock.getsockname()[0])
    except OSError:pass
    if os.name=='nt':
        try:
            cmd=['powershell.exe','-NoProfile','-NonInteractive','-Command',"Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.AddressState -eq 'Preferred'} | Select-Object -ExpandProperty IPAddress | ConvertTo-Json -Compress"]
            result=subprocess.run(cmd,capture_output=True,text=True,timeout=5,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            data=json.loads(result.stdout)
            for value in ([data] if isinstance(data,str) else data or []):add(value)
        except (OSError,ValueError,TypeError,subprocess.TimeoutExpired):pass
    try:
        for result in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET):add(result[4][0])
    except OSError:pass
    return found

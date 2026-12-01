# Read-only Windows Bluetooth/controller diagnostics. No pairing or output writes.
[CmdletBinding()]
param(
    [ValidateRange(0, 60)][int]$Seconds = 15,
    [string]$OutputPath = '',
    [ValidatePattern('^[A-Za-z0-9_-]{1,40}$')][string]$CaptureLabel = 'capture'
)
$ErrorActionPreference = 'Stop'
if ([Environment]::OSVersion.Platform -ne 'Win32NT') {
    throw 'Run this script in Windows PowerShell on the affected Windows PC.'
}
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class StudioWindowsReadOnly {
    public static bool IsTargetController(int vid, int pid) {
        return vid==0x2dc8 || (vid==0x045e && (pid==0x0b05 || pid==0x0b13 || pid==0x0b22));
    }
    [StructLayout(LayoutKind.Sequential)]
    struct Device { public IntPtr handle; public uint type; }
    [StructLayout(LayoutKind.Sequential)]
    struct Pad { public ushort buttons; public byte lt,rt; public short lx,ly,rx,ry; }
    [StructLayout(LayoutKind.Sequential)]
    struct State { public uint packet; public Pad pad; }
    [DllImport("user32.dll", SetLastError=true)]
    static extern uint GetRawInputDeviceList([In,Out] Device[] devices, ref uint count, uint size);
    [DllImport("user32.dll", EntryPoint="GetRawInputDeviceInfoW", SetLastError=true)]
    static extern uint Info(IntPtr device,uint command,IntPtr data,ref uint size);
    [DllImport("hid.dll")]
    static extern int HidP_GetCaps(IntPtr data,IntPtr caps);
    [DllImport("xinput1_4.dll")]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    static extern uint XInputGetState(uint index,out State state);
    public static object[] HidNodes() {
        var result = new List<object>();
        uint count=0, itemSize=(uint)Marshal.SizeOf(typeof(Device));
        if(GetRawInputDeviceList(null,ref count,itemSize)==uint.MaxValue)
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        if(count==0)return result.ToArray();
        var nodes=new Device[count];
        uint actual=GetRawInputDeviceList(nodes,ref count,itemSize);
        if(actual==uint.MaxValue)
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        for(int i=0;i<actual;i++) {
            if(nodes[i].type!=2)continue;
            IntPtr info=Marshal.AllocHGlobal(32), pp=IntPtr.Zero, caps=IntPtr.Zero;
            try {
                Marshal.WriteInt32(info,32); uint n=32;
                if(Info(nodes[i].handle,0x2000000b,info,ref n)==uint.MaxValue)continue;
                int vid=Marshal.ReadInt32(info,8),pid=Marshal.ReadInt32(info,12);
                if(!IsTargetController(vid,pid))continue;
                var row=new Dictionary<string,object>();
                row["node"]=result.Count+1;
                row["vid"]=vid.ToString("x4");row["pid"]=pid.ToString("x4");
                row["usage_page"]=(ushort)Marshal.ReadInt16(info,20);
                row["usage"]=(ushort)Marshal.ReadInt16(info,22);
                uint length=0;
                Info(nodes[i].handle,0x20000005,IntPtr.Zero,ref length);
                if(length>0 && length<=1048576) {
                    pp=Marshal.AllocHGlobal((int)length);
                    if(Info(nodes[i].handle,0x20000005,pp,ref length)!=uint.MaxValue) {
                        caps=Marshal.AllocHGlobal(64);
                        int status=HidP_GetCaps(pp,caps);row["caps_status"]=status;
                        if(status==0x00110000) {
                            row["input_bytes_with_id"]=(ushort)Marshal.ReadInt16(caps,4);
                            row["output_bytes_with_id"]=(ushort)Marshal.ReadInt16(caps,6);
                            row["input_button_caps"]=(ushort)Marshal.ReadInt16(caps,46);
                            row["input_value_caps"]=(ushort)Marshal.ReadInt16(caps,48);
                        }
                    }
                }
                result.Add(row);
            } finally {
                Marshal.FreeHGlobal(info);
                if(pp!=IntPtr.Zero)Marshal.FreeHGlobal(pp);
                if(caps!=IntPtr.Zero)Marshal.FreeHGlobal(caps);
            }
        }
        return result.ToArray();
    }
    public static object[] XInputStates() {
        var rows=new List<object>();
        for(uint i=0;i<4;i++) {
            State s;uint error=XInputGetState(i,out s);
            var row=new Dictionary<string,object>();row["slot"]=i;row["error"]=error;
            if(error==0) {
                row["buttons"]=s.pad.buttons;row["lt"]=s.pad.lt;row["rt"]=s.pad.rt;
                row["lx"]=s.pad.lx;row["ly"]=s.pad.ly;row["rx"]=s.pad.rx;row["ry"]=s.pad.ry;
            }
            rows.Add(row);
        }
        return rows.ToArray();
    }
}
'@
if ([string]::IsNullOrWhiteSpace($OutputPath)) {
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
    $OutputPath = Join-Path (Get-Location) "Ultimate2Studio-Windows-$CaptureLabel-$stamp.json"
}
$report = [ordered]@{
    schema = 1
    capture_label = $CaptureLabel
    collected_utc = [DateTime]::UtcNow.ToString('o')
    scope = 'Read-only PnP/HID capabilities and XInput states. No keyboard/mouse capture; no controller output, firmware, pairing or driver changes. No device addresses or instance paths are saved.'
    os = $null
    bluetooth_adapters = @()
    controller_drivers = @()
    hid_nodes = @()
    xinput_changes = @()
    errors = @()
}
try {
    $report.os = Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,OSArchitecture
    $report.bluetooth_adapters = @(Get-CimInstance Win32_PnPEntity | Where-Object {
        $_.PNPClass -eq 'Bluetooth' -and $_.PNPDeviceID -match '^(USB|PCI)\\'
    } | Select-Object Name,Manufacturer,Service,Status)
    $report.controller_drivers = @(Get-CimInstance Win32_PnPSignedDriver | Where-Object {
        $_.DeviceID -match '(?i)(045e.*(?:0b05|0b13|0b22)|2dc8)'
    } | Select-Object DeviceName,DriverProviderName,DriverVersion,InfName)
} catch { $report.errors += 'PnP inventory: ' + $_.Exception.Message }
try { $report.hid_nodes = @([StudioWindowsReadOnly]::HidNodes()) }
catch { $report.errors += 'HID capabilities: ' + $_.Exception.Message }
Write-Host "For $Seconds seconds: leave neutral, press A/B/Minus/Plus, move each stick separately, squeeze each trigger."
Write-Host 'This reads XInput only; it does not capture keyboard or mouse input. Close other controller tools first.'
$previous = ''
$watch = [Diagnostics.Stopwatch]::StartNew()
try {
    do {
        $states = @([StudioWindowsReadOnly]::XInputStates())
        $key = ConvertTo-Json -InputObject $states -Compress -Depth 6
        if ($key -ne $previous) {
            $report.xinput_changes += [ordered]@{ elapsed_ms=$watch.ElapsedMilliseconds; slots=$states }
            $previous = $key
        }
        if ($watch.Elapsed.TotalSeconds -lt $Seconds) { Start-Sleep -Milliseconds 100 }
    } while ($watch.Elapsed.TotalSeconds -lt $Seconds)
} catch { $report.errors += 'XInput: ' + $_.Exception.Message }
$report | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $OutputPath -Encoding UTF8
Write-Host "Saved $OutputPath"
Write-Host 'A connected XInput slot has error 0. Error 1167 means that slot has no XInput device.'

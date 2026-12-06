param([string]$PidList = '0')
$ErrorActionPreference = 'Stop'
$targets = @($PidList.Split(',') | ForEach-Object { [int]$_ } | Where-Object { $_ -gt 0 })
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class B1WindowReadOnly {
  public delegate bool EnumProc(IntPtr window, IntPtr state);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc callback, IntPtr state);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  public static int ForegroundPid() { uint pid; GetWindowThreadProcessId(GetForegroundWindow(), out pid); return (int)pid; }
  public static int[] VisiblePids() {
    var pids = new List<int>();
    EnumWindows((window, state) => { if (IsWindowVisible(window)) { uint pid; GetWindowThreadProcessId(window, out pid); pids.Add((int)pid); } return true; }, IntPtr.Zero);
    return pids.ToArray();
  }
}
'@
$visible = @([B1WindowReadOnly]::VisiblePids() | Where-Object { $targets -contains $_ })
$processes = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $targets -contains $_.Id } | ForEach-Object {
  @{ pid = $_.Id; workingSetBytes = $_.WorkingSet64; privateBytes = $_.PrivateMemorySize64; cpuSeconds = $_.CPU }
})
$virtualProcesses = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -in @('vmwp','vmware-vmx','VirtualBoxVM','WindowsSandbox','mstsc') } | ForEach-Object { @{ pid = $_.Id; kind = $_.ProcessName } })
$virtualServices = @(Get-Service -Name 'vmms','vmcompute' -ErrorAction SilentlyContinue | ForEach-Object { @{ name = $_.Name; status = $_.Status.ToString() } })
@{ observedAtUtc = [DateTime]::UtcNow.ToString('o'); foregroundPid = [B1WindowReadOnly]::ForegroundPid(); targetVisibleWindows = $visible; processes = $processes; virtualizationProcesses = $virtualProcesses; virtualizationServices = $virtualServices; isolationAvailable = $false } | ConvertTo-Json -Depth 5 -Compress

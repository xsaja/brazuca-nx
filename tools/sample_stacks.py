# Diagnostic, for lldb: attach to a running renut.exe and take N samples of every thread's stack (Interval s apart),
# written to a text file. Run as: lldb -b -o "command script import tools/sample_stacks.py" -o "sample PID N OUT"
import time
import lldb

def sample(debugger, command, result, internal_dict):
    pid, count, out = command.split()[0], int(command.split()[1]), command.split()[2]
    debugger.SetAsync(False)
    target = debugger.CreateTarget("")
    error = lldb.SBError()
    process = target.AttachToProcessWithID(debugger.GetListener(), int(pid), error)
    if not error.Success():
        result.AppendMessage("attach failed: " + str(error))
        return
    with open(out, "w") as f:
        for k in range(count):
            if k:
                debugger.SetAsync(True)
                process.Continue()
                time.sleep(0.137)
                process.Stop()
                time.sleep(0.05)
                debugger.SetAsync(False)
            f.write("=== sample %d\n" % k)
            for thread in process:
                f.write("--- thread %d\n" % thread.GetThreadID())
                for frame in list(thread)[:40]:
                    f.write("  %s\n" % (frame.GetFunctionName() or hex(frame.GetPC())))
    process.Detach()
    result.AppendMessage("wrote " + out)

def __lldb_init_module(debugger, internal_dict):
    debugger.HandleCommand("command script add -f sample_stacks.sample sample")

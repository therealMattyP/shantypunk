#python
TARGET = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\modo_recursive_diagnostics.py"
globals()["__file__"] = TARGET
with open(TARGET, "rb") as source:
    exec(compile(source.read(), TARGET, "exec"), globals(), globals())

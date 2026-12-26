import inspect
import importlib

modules = [
    "app.services.docker_sandbox",
    "app.agents.tester_agent",
]

for module_name in modules:
    print("\nMODULE:", module_name)
    try:
        module = importlib.import_module(module_name)
        for name, obj in inspect.getmembers(module, inspect.isclass):
            if "Docker" in name or "Tester" in name or "Sandbox" in name:
                print("\nCLASS:", name)
                try:
                    print("CONSTRUCTOR:", inspect.signature(obj))
                except Exception:
                    pass
                for method_name, method in inspect.getmembers(obj, inspect.isfunction):
                    print("METHOD:", method_name, inspect.signature(method))
                    try:
                        print(inspect.getsource(method))
                    except Exception:
                        pass
    except Exception as exc:
        print("IMPORT ERROR:", repr(exc))

print("\n===== INSPECTION COMPLETE =====")

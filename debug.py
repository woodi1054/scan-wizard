import sys
import traceback

with open("debug_log.txt", "w") as f:
    try:
        import app
        f.write("Import ok!\n")
    except Exception as e:
        f.write("Error occurred:\n")
        traceback.print_exc(file=f)

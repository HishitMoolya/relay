import argparse
import sys
if sys.version_info < (3,11):
    sys.exit("Relay requires Python 3.11 or newer")

from relay.server import serve

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start Relay on this computer")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--no-browser",action="store_true")
    args = parser.parse_args()
    serve(args.port,not args.no_browser)

from scanner import main, realtime_main
from config import REALTIME_ENABLED


if __name__ == "__main__":
    realtime_main() if REALTIME_ENABLED else main()

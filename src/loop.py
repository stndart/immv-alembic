from time import sleep


def main():
    print("Looping... Press Ctrl+C to stop")
    try:
        while True:
            sleep(1)
    except KeyboardInterrupt:
        print("Stopping...")

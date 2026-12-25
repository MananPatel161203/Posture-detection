import subprocess
import sys


def run_command(command):
    try:
        result = subprocess.run(command, check=True, text=True, shell=True, capture_output=True)
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {command}")
        print(e.stderr)
        sys.exit(1)


def git_push():
    message = input("Enter your commit message: ")
    if not message.strip():
        print("Commit message cannot be empty. Aborting.")
        sys.exit(1)

    run_command("git add .")
    run_command(f'git commit -m "{message}"')
    run_command("git push -u origin main")
    print("Successfully pushed to GitHub!")


if __name__ == "__main__":
    git_push()

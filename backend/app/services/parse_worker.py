"""Short-lived, bounded document reader. No paths or secrets in the wire format."""

import json
import sys

from app.ai.resume_intelligence import ResumeParseError, parse_resume

if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
    limit = int(sys.argv[2])
    try:
        parsed = parse_resume(
            sys.stdin.buffer.read(limit + 1), "upload." + sys.argv[1], max_file_bytes=limit
        )
    except ResumeParseError as error:
        print(json.dumps({"error": error.code}))
    else:
        sys.stdout.buffer.write(parsed.model_dump_json().encode())

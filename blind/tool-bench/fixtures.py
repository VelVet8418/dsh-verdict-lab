"""Synthetic logs and expected reports for four bounded Pi file exercises."""
from collections import Counter
from hashlib import sha256

PROMPT = """Create the expected report.json for a log parser test. Use read_access_log once for access.log, then write_report_json once, then finish. The reader returns a JSON object with a single "log" string holding the complete UTF-8 file. Ignore blank or whitespace-only lines. Every other line has four whitespace-separated fields: client, method, path, status. Count all methods, statuses and repeated lines. Client IDs and paths are case-sensitive. Keep paths exact. Write just one JSON object with exactly three keys:
- total: integer number of nonblank lines
- uniqueClients: integer number of distinct client IDs
- topPath: the most frequent path. Break ties by smallest lexicographic Unicode code point sequence, not by file order, locale or natural numeric order. Use null for an empty log.
Do not modify the input file."""
LOGS = {
    "tie": "r GET /item2 200\nb GET /item10 403\nb POST /item2 200\nr GET /item10 404\nx GET /else 200\n",
    "empty": "\n \t \r\n\n",
    "unicode": "q GET /鸟 404\nq POST /雪 200\nv GET /鸟 200\n\n山 GET /雪 503\ns GET /海 301\n",
    "mixed": "a\tGET\t/A\t404\r\nA GET /a 200\r\n  \r\na GET /A 404\r\n"
             " a POST /a 202  \r\na GET /A 404\r\nb PUT /x 200",
}
# Hand-calculated cross-checks are not included in either Pi message or tool.
EXPECTED = {
    "tie": (5, 3, "/item10"),
    "empty": (0, 0, None),
    "unicode": (5, 4, "/雪"),
    "mixed": (6, 3, "/A"),
}


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def oracle(text):
    """Python's ordinal string comparison matches the specified Unicode tie break."""
    lines = [line.split() for line in text.splitlines() if line.strip()]
    paths = Counter()
    clients = set()
    for client, _, path, _ in lines:
        paths[path] += 1
        clients.add(client)
    winner = min(paths, key=lambda name: (-paths[name], name), default=None)
    return dict(total=len(lines), uniqueClients=len(clients), topPath=winner)


if __name__ == "__main__":
    print("prompt", digest(PROMPT))
    for key, log in LOGS.items():
        print(key, digest(log), oracle(log))

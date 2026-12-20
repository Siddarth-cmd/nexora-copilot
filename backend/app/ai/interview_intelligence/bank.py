"""Versioned, independently authored interview practice material.

Each concept has a human-readable criterion and accepted textual alternatives.
The alternatives measure observable coverage, not proof of correctness.
"""

VERSION = "interview-bank-1"

# topic: (beginner, intermediate, advanced), each (question, concepts, misconceptions)
TECHNICAL = {
    "Programming fundamentals": [
        (
            "Explain variables, data types and control flow.",
            [
                "variable|storage|identifier",
                "data type|integer|string|boolean",
                "condition|branch|loop",
            ],
            ["all variables are immutable"],
        ),
        (
            "How would you validate an input and handle an unexpected value?",
            ["validation|validate|check", "exception|error|invalid", "test|boundary|edge case"],
            ["ignore all errors"],
        ),
        (
            "Explain how to diagnose a program producing inconsistent results.",
            ["reproduce|reproduction", "debug|trace|log", "isolate|test|hypothesis"],
            ["randomly change code"],
        ),
    ],
    "Data structures and algorithms": [
        (
            "Compare an array with a linked list for accessing and inserting elements.",
            ["index|random access", "link|pointer|node", "insertion|insert|shift"],
            ["linked list random access is constant time"],
        ),
        (
            "Explain binary search, its prerequisite and time complexity.",
            [
                "sorted|ordered|monotonic",
                "half|halves|midpoint|divide|dividing",
                "logarithmic|o(log n)|log n",
            ],
            ["works on unsorted arrays", "linear time"],
        ),
        (
            "When would a hash map be a poor choice compared with an ordered structure?",
            ["ordering|sorted|range query", "collision|hash collision", "memory|worst case"],
            ["hash maps are always ordered"],
        ),
    ],
    "Object-oriented programming": [
        (
            "Explain encapsulation, inheritance and polymorphism.",
            [
                "encapsulation|hide state|data hiding",
                "inheritance|subclass|extends",
                "polymorphism|override|dynamic dispatch",
            ],
            ["all methods must be public"],
        ),
        (
            "Compare composition and inheritance when building reusable components.",
            [
                "composition|has-a|delegate",
                "inheritance|is-a|subclass",
                "coupling|flexibility|reuse",
            ],
            ["composition requires inheritance"],
        ),
        (
            "How would you design a small interface to support multiple payment strategies?",
            [
                "interface|contract|abstraction",
                "strategy|polymorphism|implementation",
                "dependency injection|test|decouple",
            ],
            ["hardcode every strategy"],
        ),
    ],
    "Database management systems": [
        (
            "What are primary keys, foreign keys and transactions?",
            [
                "primary key|unique identifier",
                "foreign key|referential integrity",
                "transaction|atomic|commit",
            ],
            ["foreign keys are always unique"],
        ),
        (
            "Explain normalization and when an index helps a query.",
            [
                "normalization|redundancy|normal form",
                "index|b-tree|lookup",
                "write cost|storage|trade-off",
            ],
            ["indexes always improve writes"],
        ),
        (
            "How do transaction isolation and locking affect concurrent updates?",
            ["isolation|snapshot", "lock|concurrency|version", "lost update|deadlock|retry"],
            ["transactions eliminate all deadlocks"],
        ),
    ],
    "SQL": [
        (
            "Explain SELECT, WHERE and JOIN using a simple example.",
            ["select|columns", "where|filter|predicate", "join|combine|matching rows"],
            ["where sorts rows"],
        ),
        (
            "Compare INNER JOIN and LEFT JOIN when some rows have no match.",
            [
                "inner join|matched rows|matching rows",
                "left join|all left|left table",
                "null|unmatched|missing",
            ],
            ["left join discards unmatched left rows"],
        ),
        (
            "How would you identify duplicate rows and investigate a slow SQL query?",
            ["group by|count|having", "explain|query plan", "index|scan|filter"],
            ["delete all rows"],
        ),
    ],
    "Operating systems": [
        (
            "Compare a process with a thread.",
            [
                "process|address space|memory",
                "thread|shared memory|execution",
                "scheduling|context switch|concurrency",
            ],
            ["threads never share memory"],
        ),
        (
            "Explain deadlock and one way to avoid it.",
            ["mutual exclusion|lock|resource", "circular wait|cycle", "ordering|timeout|avoidance"],
            ["deadlock fixes itself always"],
        ),
        (
            "How do virtual memory and paging affect performance?",
            ["virtual address|virtual memory", "page|paging|page table", "page fault|swap|latency"],
            ["virtual memory is infinite"],
        ),
    ],
    "Computer networks": [
        (
            "Compare TCP and UDP.",
            ["tcp|reliable|connection", "udp|connectionless|datagram", "ordering|latency|delivery"],
            ["udp guarantees delivery"],
        ),
        (
            "What happens when a browser opens an HTTPS URL?",
            ["dns|resolve|address", "tls|certificate|handshake", "http|request|response"],
            ["https sends plaintext"],
        ),
        (
            "How would you distinguish a DNS problem from a service timeout?",
            ["dns|resolution|lookup", "timeout|connectivity|port", "logs|trace|test"],
            ["dns has nothing to do with hostnames"],
        ),
    ],
    "Web development": [
        (
            "Explain the roles of HTML, CSS and JavaScript in a web page.",
            ["html|structure|markup", "css|style|layout", "javascript|interaction|behavior"],
            ["css executes server requests"],
        ),
        (
            "How do you handle a failed asynchronous API request in a web interface?",
            ["loading|pending|state", "error|catch|failure", "retry|feedback|preserve"],
            ["ignore failures"],
        ),
        (
            "Explain how browser rendering and state updates affect performance.",
            ["render|re-render", "state|update|reactive", "memo|measure|profiling|batch"],
            ["always rerender everything"],
        ),
    ],
    "REST APIs": [
        (
            "Explain HTTP GET, POST and status codes in a REST API.",
            ["get|read|retrieve", "post|create|submit", "status code|status codes|200|201|400|404"],
            ["get always changes state"],
        ),
        (
            "How would you validate and authorize an API request before updating a resource?",
            [
                "validation|schema|input",
                "authentication|authorization|ownership",
                "transaction|version|error",
            ],
            ["trust the client blindly"],
        ),
        (
            "How would you design pagination and idempotency for a busy API?",
            [
                "pagination|cursor|offset|limit",
                "idempotency|idempotent|request key",
                "retry|duplicate|consistent",
            ],
            ["retry creates duplicates"],
        ),
    ],
    "Python": [
        (
            "Compare a Python list and tuple.",
            ["list|mutable|change", "tuple|immutable", "index|sequence|ordered"],
            ["tuples are mutable", "lists are immutable"],
        ),
        (
            "Explain Python exception handling and context managers.",
            ["try|except|exception", "finally|cleanup", "with|context manager|resource"],
            ["catching exceptions automatically fixes errors"],
        ),
        (
            "How would you improve a memory-heavy Python data-processing operation?",
            ["generator|iterator|lazy", "chunk|stream|batch", "profile|measure|memory"],
            ["copy everything into memory"],
        ),
    ],
    "Java": [
        (
            "Explain Java classes, objects and interfaces.",
            ["class|blueprint", "object|instance", "interface|contract"],
            ["interfaces are objects always"],
        ),
        (
            "Compare ArrayList and HashMap in Java.",
            ["arraylist|list|index", "hashmap|key|value", "lookup|ordering|complexity"],
            ["hashmap guarantees insertion order"],
        ),
        (
            "How would you handle exceptions and resource cleanup in Java?",
            [
                "try|catch|exception",
                "finally|try-with-resources|close",
                "specific|checked|unchecked",
            ],
            ["ignore exceptions"],
        ),
    ],
    "JavaScript and TypeScript": [
        (
            "Compare let and const in JavaScript.",
            [
                "let|reassign|mutable binding",
                "const|constant binding|cannot reassign",
                "block scope|block-scoped",
            ],
            ["const makes every object immutable"],
        ),
        (
            "Explain promises and async/await in JavaScript.",
            ["promise|pending|fulfilled|rejected", "async|await", "catch|error|rejection"],
            ["await blocks the entire browser"],
        ),
        (
            "How does TypeScript help maintain a large JavaScript application?",
            [
                "type|interface|compile time",
                "generic|union|narrowing",
                "runtime validation|runtime|test",
            ],
            ["typescript types enforce runtime validation automatically"],
        ),
    ],
    "Git": [
        (
            "Explain commit, branch and merge.",
            ["commit|snapshot|history", "branch|pointer|independent", "merge|combine|integrate"],
            ["commit always pushes"],
        ),
        (
            "How would you resolve a merge conflict safely?",
            ["inspect|status|diff", "resolve|edit|conflict", "test|commit|merge"],
            ["delete all branch history"],
        ),
        (
            "Compare revert and reset for correcting a shared branch.",
            ["revert|new commit|undo", "reset|move pointer|history", "shared|safe|coordination"],
            ["reset is always safe on shared branches"],
        ),
    ],
    "Software testing": [
        (
            "Compare unit, integration and end-to-end tests.",
            [
                "unit|isolated|function",
                "integration|interaction|components",
                "end-to-end|workflow|full system",
            ],
            ["all tests are the same"],
        ),
        (
            "How would you test an API that accepts student profile updates?",
            [
                "valid|happy path|success",
                "invalid|boundary|error",
                "authorization|ownership|isolation",
            ],
            ["only test success"],
        ),
        (
            "How would you design tests to catch intermittent concurrency bugs?",
            [
                "concurrent|parallel|race",
                "repeat|reproduce|deterministic",
                "assert|invariant|consistency",
            ],
            ["ignore intermittent tests"],
        ),
    ],
    "DevOps fundamentals": [
        (
            "Explain continuous integration and deployment pipelines.",
            ["ci|continuous integration|build", "test|tests|validation", "deployment|release|cd"],
            ["ci means manual testing only"],
        ),
        (
            "How would you make a deployment reversible?",
            ["version|artifact|image", "rollback|revert", "monitor|health check|verification"],
            ["delete previous versions"],
        ),
        (
            "What would you monitor when a new release begins failing?",
            ["logs|logging", "metrics|latency|error rate", "rollback|alert|trace"],
            ["ignore health checks"],
        ),
    ],
    "Cloud fundamentals": [
        (
            "Explain virtual machines, containers and managed services.",
            [
                "virtual machine|vm|guest",
                "container|image|isolation",
                "managed service|provider|maintenance",
            ],
            ["containers always require separate operating systems"],
        ),
        (
            "How would you choose storage for application files and relational records?",
            ["object storage|blob|files", "database|relational|sql", "access control|backup|cost"],
            ["store passwords in public buckets"],
        ),
        (
            "Explain how scaling and availability affect a cloud architecture.",
            [
                "horizontal|vertical|scaling",
                "availability|redundancy|failover",
                "load balancing|latency|cost",
            ],
            ["a single instance guarantees availability"],
        ),
    ],
    "Cybersecurity fundamentals": [
        (
            "Compare authentication and authorization.",
            [
                "authentication|identity|who",
                "authorization|permission|access",
                "least privilege|ownership|role",
            ],
            ["authentication and authorization are identical"],
        ),
        (
            "How would you reduce injection risks in an API?",
            [
                "parameterized|prepared statement|parameter",
                "validation|input",
                "least privilege|output encoding|escaping",
            ],
            ["concatenate untrusted sql"],
        ),
        (
            "Explain how to respond to a suspected leaked application credential.",
            ["revoke|rotate|invalidate", "audit|investigate|logs", "scope|notify|contain"],
            ["publish the leaked credential"],
        ),
    ],
}
BEHAVIORAL = [
    ("Teamwork", "Describe a time you worked with others on an academic or practical task."),
    ("Leadership", "Describe a situation where you helped organize work or guide others."),
    ("Conflict resolution", "Describe a disagreement and how you handled it."),
    ("Failure", "Describe a setback and what you learned."),
    ("Deadlines", "Describe a time you managed a tight deadline."),
    ("Communication", "Describe how you explained a difficult idea to someone."),
    ("Learning", "Describe how you learned an unfamiliar technology."),
    ("Problem-solving", "Describe a difficult problem and the steps you took."),
    ("Project ownership", "Describe a task you personally took responsibility for."),
    ("Ethical decision-making", "Describe how you would handle an ethical dilemma in a team."),
]
HR = [
    ("Motivation", "Why are you interested in this role?"),
    ("Career direction", "What would you like to learn during your first internship?"),
    ("Strengths", "Describe a strength and a concrete example that supports it."),
    ("Growth", "Describe a skill you are improving and how you measure progress."),
    ("Work preferences", "How do you organize your work when priorities change?"),
    ("Feedback", "How do you respond to constructive feedback?"),
]
PROJECT = [
    ("Problem", "What problem did the project address, and who was it intended to help?"),
    ("Architecture", "Describe its actual architecture and explain a design choice."),
    ("Technology", "Which technologies did you actually use, and why?"),
    ("Implementation", "Describe a concrete implementation decision and your contribution."),
    (
        "Database",
        "If the project stored data, explain its design. Otherwise discuss a suitable approach.",
    ),
    ("Testing", "What testing did you actually perform, and what would you add?"),
    ("Security", "What security considerations applied, and what remains?"),
    ("Performance", "How would you investigate a performance bottleneck in this project?"),
    ("Trade-offs", "Describe a trade-off and a limitation of the current design."),
    ("Improvement", "What would you improve next and why?"),
]
CODING = [
    (
        "Pair sum",
        "Given a list of integers and a target, return indices of two distinct elements whose sum equals the target, or an empty result.",
        "2 ≤ n ≤ 100000; numbers may repeat; exactly one result is not guaranteed.",
        "[2,7,11,15], target=9",
        "[0,1]",
        ["hash map|dictionary|map|complement", "index|indices", "o(n)|linear"],
    ),
    (
        "Palindrome",
        "Determine whether a string is a palindrome after ignoring non-alphanumeric characters and case.",
        "0 ≤ length ≤ 100000; handle empty strings.",
        "'A man, a plan, a canal: Panama'",
        "true",
        ["two pointers|left|right|reverse", "lower|case|alphanumeric", "o(n)|linear"],
    ),
    (
        "Balanced brackets",
        "Decide whether a sequence of brackets is balanced.",
        "0 ≤ length ≤ 100000; only ()[]{}.",
        "'([])'",
        "true",
        ["stack|push|pop", "match|pair|closing", "o(n)|linear"],
    ),
    (
        "Frequency count",
        "Return a mapping from each input value to its frequency.",
        "0 ≤ n ≤ 100000; values may repeat.",
        "[1,2,1]",
        "{1:2,2:1}",
        ["map|dictionary|hash", "count|increment", "o(n)|linear"],
    ),
    (
        "Binary search",
        "Return the index of a target in a sorted list, or -1 if absent.",
        "0 ≤ n ≤ 100000; list sorted ascending.",
        "[1,3,7], target=3",
        "1",
        ["mid|middle|half", "left|right|low|high", "o(log n)|logarithmic"],
    ),
    (
        "Merge intervals",
        "Merge overlapping closed intervals and return sorted nonoverlapping intervals.",
        "0 ≤ n ≤ 100000; start ≤ end.",
        "[[1,3],[2,6],[8,10]]",
        "[[1,6],[8,10]]",
        ["sort|sorted", "overlap|end|max", "o(n log n)|logarithmic"],
    ),
]
LEVELS = ("beginner", "intermediate", "advanced")


def technical_bank():
    return [
        {
            "id": f"technical-{topic_index}-{i}",
            "topic": topic,
            "kind": "technical",
            "difficulty": LEVELS[i],
            "text": question,
            "concepts": concepts,
            "misconceptions": misconceptions,
        }
        for topic_index, (topic, entries) in enumerate(TECHNICAL.items())
        for i, (question, concepts, misconceptions) in enumerate(entries)
    ]


def discussion_bank(items, kind):
    return [
        {
            "id": f"{kind}-{i}",
            "topic": topic,
            "kind": kind,
            "difficulty": LEVELS[i % 3],
            "text": question,
            "concepts": [],
            "misconceptions": [],
        }
        for i, (topic, question) in enumerate(items)
    ]


def coding_bank():
    return [
        {
            "id": f"coding-{i}",
            "topic": title,
            "kind": "coding",
            "difficulty": LEVELS[i % 3],
            "text": problem,
            "constraints": constraints,
            "example_input": example,
            "example_output": output,
            "concepts": concepts,
            "misconceptions": [],
        }
        for i, (title, problem, constraints, example, output, concepts) in enumerate(CODING)
    ]

"""roadmap.sh integration for learning plans.

Licensing: roadmap.sh content (topic descriptions, curated resource lists, diagrams) may
not be copied into other products — only LINKED. So this module stores:
  * roadmap slugs/titles (to build https://roadmap.sh/<slug> links),
  * our OWN stage checkpoints (generic topic names, written by us) used to scope what to
    study at each level, and
  * which roadmaps have Projects / Interview-questions pages (verified Nov 2026).
The candidate studies and tracks progress on roadmap.sh itself.

Mapping:  JD title → role roadmap;  JD/CV skill → skill roadmap;  competency → roadmaps;
          demonstrated score + target level → which stages (beginner → advanced).
"""

import re
from dataclasses import dataclass, field
from typing import Literal

BASE_URL = "https://roadmap.sh"
Stage = Literal["beginner", "intermediate", "advanced"]
STAGES: tuple[Stage, ...] = ("beginner", "intermediate", "advanced")


@dataclass(frozen=True)
class Roadmap:
    slug: str
    title: str
    kind: Literal["role", "skill"]
    stages: dict[str, tuple[str, ...]] = field(default_factory=dict)
    has_projects: bool = False
    questions_slug: str | None = None  # https://roadmap.sh/questions/<slug>

    @property
    def url(self) -> str:
        return f"{BASE_URL}/{self.slug}"

    @property
    def projects_url(self) -> str | None:
        return f"{BASE_URL}/{self.slug}/projects" if self.has_projects else None

    @property
    def questions_url(self) -> str | None:
        return f"{BASE_URL}/questions/{self.questions_slug}" if self.questions_slug else None


def _rm(
    slug: str,
    title: str,
    kind: Literal["role", "skill"] = "skill",
    b: tuple[str, ...] = (),
    i: tuple[str, ...] = (),
    a: tuple[str, ...] = (),
    projects: bool = False,
    questions: str | None = None,
) -> Roadmap:
    stages = {k: v for k, v in (("beginner", b), ("intermediate", i), ("advanced", a)) if v}
    return Roadmap(slug, title, kind, stages, projects, questions)


# Stage checkpoints below are our own summaries of what each level should cover.
ROADMAPS: dict[str, Roadmap] = {
    r.slug: r
    for r in [
        # ------------------------------------------------------------------ role-based
        _rm(
            "backend",
            "Backend Developer",
            "role",
            b=(
                "HTTP & how the web works",
                "One backend language in depth",
                "Relational DB & SQL",
                "REST API basics",
                "Git",
            ),
            i=(
                "Authentication & authorization (JWT, OAuth2)",
                "Caching (Redis)",
                "Testing strategy",
                "Message queues",
                "Docker & CI basics",
            ),
            a=(
                "Scalability & distributed systems",
                "Database scaling & replication",
                "Observability",
                "Security hardening",
                "Architectural patterns",
            ),
            projects=True,
            questions="backend",
        ),
        _rm(
            "frontend",
            "Frontend Developer",
            "role",
            b=(
                "HTML semantics & accessibility",
                "CSS layout (Flexbox/Grid)",
                "JavaScript & DOM",
                "Git",
            ),
            i=(
                "A framework (Vue/React)",
                "State management",
                "TypeScript",
                "Build tools",
                "Testing UI",
            ),
            a=(
                "Web performance & Core Web Vitals",
                "Rendering strategies (SSR/SSG)",
                "Web security",
                "Design systems & component architecture",
            ),
            projects=True,
            questions="frontend",
        ),
        _rm(
            "full-stack",
            "Full Stack Developer",
            "role",
            b=("Frontend fundamentals", "Backend fundamentals", "SQL database"),
            i=("End-to-end auth", "Deployment & CI/CD", "API design"),
            a=("Scaling a full product", "Cloud infrastructure", "Monitoring"),
            questions="full-stack",
        ),
        _rm(
            "devops",
            "DevOps Engineer",
            "role",
            b=("Linux & shell", "Networking basics", "Git", "One scripting language"),
            i=("Docker", "CI/CD pipelines", "Cloud provider basics", "Infrastructure as code"),
            a=(
                "Kubernetes in production",
                "Observability (metrics, logs, traces)",
                "Incident response & SRE practices",
                "Security & secrets management",
            ),
            projects=True,
            questions="devops",
        ),
        _rm(
            "qa",
            "QA Engineer",
            "role",
            b=(
                "Testing fundamentals & test levels",
                "Test case design techniques",
                "Bug reporting",
            ),
            i=("API testing", "UI automation", "Test management & CI integration"),
            a=("Performance & security testing", "Test strategy & quality metrics"),
        ),
        _rm(
            "software-architect",
            "Software Architect",
            "role",
            i=("Architecture styles", "Design principles", "Documentation of decisions"),
            a=("Distributed system trade-offs", "Enterprise integration", "Leading tech strategy"),
        ),
        _rm(
            "engineering-manager",
            "Engineering Manager",
            "role",
            i=("1:1s & feedback", "Delivery & planning", "Hiring"),
            a=("Org design", "Stakeholder management", "Technical strategy"),
        ),
        _rm(
            "data-engineer",
            "Data Engineer",
            "role",
            b=("SQL", "Python", "Data modelling"),
            i=("Batch pipelines & orchestration", "Data warehouses", "Streaming basics"),
            a=("Data quality & governance", "Scaling pipelines"),
        ),
        _rm(
            "ai-engineer",
            "AI Engineer",
            "role",
            b=("LLM basics & APIs", "Prompting"),
            i=("RAG & embeddings", "Evaluation", "Agents & tool use"),
            a=("Production LLM systems", "Safety & cost optimisation"),
        ),
        _rm("android", "Android Developer", "role", questions=None),
        _rm("ios", "iOS Developer", "role"),
        _rm("cyber-security", "Cyber Security", "role"),
        _rm("postgresql-dba", "PostgreSQL DBA", "role"),
        _rm("product-manager", "Product Manager", "role"),
        _rm("technical-writer", "Technical Writer", "role"),
        # ------------------------------------------------------------------ skill-based
        _rm(
            "java",
            "Java",
            b=("Syntax, OOP & collections", "Exceptions", "Build tools (Maven/Gradle)"),
            i=("Generics & streams", "Concurrency basics", "JVM memory & GC basics", "JUnit"),
            a=("Advanced concurrency", "JVM tuning & profiling", "Modern Java features"),
            questions="java",
        ),
        _rm(
            "spring-boot",
            "Spring Boot",
            b=(
                "IoC & dependency injection",
                "Starters & auto-configuration",
                "REST controllers (Spring MVC)",
            ),
            i=(
                "Spring Data JPA & transactions",
                "Spring Security & JWT",
                "Testing (MockMvc, @SpringBootTest)",
            ),
            a=(
                "Actuator & observability",
                "Spring Cloud (gateway, config, resilience)",
                "Performance tuning",
            ),
            questions="spring-boot",
        ),
        _rm(
            "python",
            "Python",
            b=("Syntax & data structures", "Modules & packaging"),
            i=("OOP & typing", "Async I/O", "Testing (pytest)"),
            a=("Performance & concurrency", "Packaging & tooling at scale"),
            questions="python",
        ),
        _rm(
            "golang",
            "Go",
            b=("Syntax & types", "Packages & modules"),
            i=("Goroutines & channels", "Testing"),
            a=("Concurrency patterns", "Profiling"),
            questions="golang",
        ),
        _rm(
            "javascript",
            "JavaScript",
            b=("Types, scope & closures", "DOM & events"),
            i=("Async (promises, async/await)", "Modules", "this & prototypes"),
            a=("Event loop internals", "Memory & performance"),
            questions="javascript",
        ),
        _rm(
            "typescript",
            "TypeScript",
            b=("Basic types & interfaces",),
            i=("Generics", "Narrowing & utility types"),
            a=("Advanced & conditional types",),
        ),
        _rm(
            "nodejs",
            "Node.js",
            b=("Modules & npm", "HTTP server basics"),
            i=("Async patterns & streams", "Express/Nest APIs", "Testing"),
            a=("Event loop & performance", "Scaling Node services"),
            questions="nodejs",
        ),
        _rm(
            "vue",
            "Vue",
            b=("Template syntax & reactivity", "Components & props/events"),
            i=("Composition API & composables", "Vue Router", "Pinia state management"),
            a=("Performance optimisation", "SSR (Nuxt)", "Testing Vue components"),
        ),
        _rm(
            "react",
            "React",
            b=("JSX & components", "State & props"),
            i=("Hooks", "Routing & data fetching", "State management"),
            a=("Performance & rendering", "Server components & SSR"),
            questions="react",
        ),
        _rm("angular", "Angular", questions="angular"),
        _rm("nextjs", "Next.js"),
        _rm(
            "sql",
            "SQL",
            b=("SELECT, JOINs & aggregation", "Schema design basics"),
            i=("Indexes", "Transactions & isolation levels", "Subqueries & CTEs"),
            a=("Query plans & optimisation", "Window functions", "Partitioning"),
            questions="sql",
        ),
        _rm("mongodb", "MongoDB"),
        _rm(
            "redis",
            "Redis",
            b=("Data types & commands",),
            i=("Caching patterns", "Pub/Sub"),
            a=("Persistence, replication & clustering",),
        ),
        _rm(
            "docker",
            "Docker",
            b=("Images & containers", "Dockerfile"),
            i=("Networking & volumes", "Docker Compose"),
            a=("Security & image optimisation",),
        ),
        _rm(
            "kubernetes",
            "Kubernetes",
            b=("Pods, Deployments & Services",),
            i=("ConfigMaps/Secrets", "Ingress", "Helm"),
            a=("Autoscaling", "Observability", "Cluster security"),
            questions="kubernetes",
        ),
        _rm(
            "aws",
            "AWS",
            b=("IAM, EC2, S3",),
            i=("VPC, RDS, Lambda",),
            a=("Well-architected design", "Cost optimisation"),
        ),
        _rm(
            "linux",
            "Linux",
            b=("Shell & filesystem",),
            i=("Processes, permissions, networking",),
            a=("Troubleshooting & performance",),
        ),
        _rm(
            "git-github",
            "Git and GitHub",
            b=("Commits, branches, merge",),
            i=("Rebase, PR workflow",),
            a=("Branching strategies, CI on GitHub",),
        ),
        _rm(
            "api-design",
            "API Design",
            b=("REST principles", "HTTP status codes"),
            i=("Pagination, versioning, errors", "Auth for APIs"),
            a=("Rate limiting & idempotency", "API governance"),
            questions="rest-api",
        ),
        _rm("graphql", "GraphQL"),
        _rm(
            "system-design",
            "System Design",
            b=("Client-server & load balancing", "Caching basics", "SQL vs NoSQL"),
            i=("Message queues & async processing", "CDN & proxies", "Database replication"),
            a=(
                "Sharding & consistency (CAP)",
                "Designing for availability",
                "Observability at scale",
            ),
            questions="system-design",
        ),
        _rm(
            "software-design-architecture",
            "Software Design & Architecture",
            b=("Clean code", "SOLID"),
            i=("Design patterns", "Layered & hexagonal architecture"),
            a=("Microservices & event-driven architecture", "DDD"),
        ),
        _rm(
            "datastructures-and-algorithms",
            "Data Structures & Algorithms",
            b=("Arrays, strings, hash maps", "Big-O"),
            i=("Trees, graphs, heaps", "Recursion & sorting", "Two pointers & sliding window"),
            a=("Dynamic programming", "Advanced graph algorithms"),
        ),
        _rm("leetcode", "LeetCode"),
        _rm(
            "code-review",
            "Code Review",
            i=("Giving & receiving review feedback",),
            a=("Review culture & standards",),
        ),
        _rm("computer-science", "Computer Science"),
        _rm("kotlin", "Kotlin"),
        _rm("flutter", "Flutter"),
        _rm("cpp", "C++"),
        _rm("aspnet-core", "ASP.NET Core"),
        _rm("php", "PHP"),
        _rm("laravel", "Laravel"),
        _rm("django", "Django"),
        _rm("terraform", "Terraform"),
        _rm("elasticsearch", "Elasticsearch"),
        _rm("rust", "Rust"),
    ]
}

SKILL_ALIASES: dict[str, str] = {
    "java": "java",
    "spring": "spring-boot",
    "spring boot": "spring-boot",
    "springboot": "spring-boot",
    "python": "python",
    "fastapi": "python",
    "django": "django",
    "go": "golang",
    "golang": "golang",
    "javascript": "javascript",
    "js": "javascript",
    "typescript": "typescript",
    "ts": "typescript",
    "node": "nodejs",
    "node.js": "nodejs",
    "nodejs": "nodejs",
    "express": "nodejs",
    "nestjs": "nodejs",
    "vue": "vue",
    "vue.js": "vue",
    "vuejs": "vue",
    "nuxt": "vue",
    "react": "react",
    "react.js": "react",
    "angular": "angular",
    "next.js": "nextjs",
    "nextjs": "nextjs",
    "sql": "sql",
    "mysql": "sql",
    "postgresql": "sql",
    "postgres": "sql",
    "oracle": "sql",
    "mongodb": "mongodb",
    "redis": "redis",
    "docker": "docker",
    "kubernetes": "kubernetes",
    "k8s": "kubernetes",
    "aws": "aws",
    "linux": "linux",
    "git": "git-github",
    "github": "git-github",
    "rest": "api-design",
    "rest api": "api-design",
    "api": "api-design",
    "graphql": "graphql",
    "microservices": "software-design-architecture",
    "kafka": "system-design",
    "rabbitmq": "system-design",
    "system design": "system-design",
    "ci/cd": "devops",
    "terraform": "terraform",
    "testing": "qa",
    "junit": "java",
    "selenium": "qa",
    "playwright": "qa",
    "kotlin": "kotlin",
    "flutter": "flutter",
    "android": "android",
    "ios": "ios",
    "swift": "ios",
    "algorithms": "datastructures-and-algorithms",
    "dsa": "datastructures-and-algorithms",
    "elasticsearch": "elasticsearch",
    "c++": "cpp",
    "c#": "aspnet-core",
    ".net": "aspnet-core",
    "php": "php",
    "laravel": "laravel",
    "rust": "rust",
}

ROLE_KEYWORDS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("devops", "sre", "platform", "infrastructure"), "devops"),
    (("full stack", "fullstack", "full-stack"), "full-stack"),
    (("frontend", "front-end", "front end", "ui developer", "web developer"), "frontend"),
    (("backend", "back-end", "back end", "server", "api developer"), "backend"),
    (("qa", "qc", "tester", "test engineer", "automation test"), "qa"),
    (("data engineer",), "data-engineer"),
    (("ai engineer", "ml engineer", "llm"), "ai-engineer"),
    (("architect",), "software-architect"),
    (("engineering manager", "head of engineering"), "engineering-manager"),
    (("android",), "android"),
    (("ios",), "ios"),
    (("security",), "cyber-security"),
)

# Competencies whose study material is a roadmap (domain, competency) → roadmap slugs.
# "role" / "skills" are resolved per candidate (JD role + missing JD skills).
COMPETENCY_ROADMAPS: dict[tuple[str, str], tuple[str, ...]] = {
    ("it", "technical_fundamentals"): ("role", "skills"),
    ("it", "system_design"): ("system-design", "software-design-architecture"),
    ("it", "problem_solving"): ("datastructures-and-algorithms",),
    ("it", "engineering_practices"): ("api-design", "code-review", "git-github"),
    # Comtor: IT vocabulary is learnt from the beginner stage of the project's role roadmap.
    ("comtor", "it_terminology"): ("role",),
}

# How far up the roadmap each seniority should go.
LEVEL_CEILING: dict[str, Stage] = {
    "intern": "beginner",
    "fresher": "beginner",
    "entry": "beginner",
    "junior": "intermediate",
    "middle": "intermediate",
    "senior": "advanced",
    "lead": "advanced",
}


def _norm(skill: str) -> str:
    return re.sub(r"\s+", " ", skill.strip().lower())


def roadmap_for_skill(skill: str) -> Roadmap | None:
    s = _norm(skill)
    slug = SKILL_ALIASES.get(s) or (s if s in ROADMAPS else None)
    return ROADMAPS.get(slug) if slug else None


def role_roadmap(
    jd_title: str | None, persona_roadmaps: tuple[str, ...] = (), skills: list[str] | None = None
) -> Roadmap:
    title = _norm(jd_title or "")
    for words, slug in ROLE_KEYWORDS:
        if any(w in title for w in words):
            return ROADMAPS[slug]
    for slug in persona_roadmaps:
        if slug in ROADMAPS and ROADMAPS[slug].kind == "role":
            return ROADMAPS[slug]
    frontend = {"vue", "react", "angular", "javascript", "typescript", "css", "html"}
    if skills and sum(_norm(s) in frontend for s in skills) > len(skills) / 2:
        return ROADMAPS["frontend"]
    return ROADMAPS["backend"]


def stages_for(current: float, level: str, assessed: bool) -> list[Stage]:
    """current: demonstrated 0..5 → where to start; level → how far to go."""
    ceiling = STAGES.index(LEVEL_CEILING.get(level, "intermediate"))
    if not assessed or current < 2.5:
        start = 0
    elif current < 3.5:
        start = 1
    else:
        start = 2
    start = min(start, ceiling)
    return list(STAGES[start : ceiling + 1])


def study_items(
    *,
    domain: str,
    competency: str,
    current: float,
    assessed: bool,
    level: str,
    jd_title: str | None,
    missing_skills: list[str],
    persona_roadmaps: tuple[str, ...],
    cv_skills: list[str] | None = None,
    max_roadmaps: int = 4,
) -> list[dict]:
    """Roadmap study items for one gap, e.g. id 'rm:spring-boot:intermediate'."""
    spec = COMPETENCY_ROADMAPS.get((domain, competency))
    if not spec:
        return []
    slugs: list[str] = []
    for entry in spec:
        if entry == "role":
            slugs.append(role_roadmap(jd_title, persona_roadmaps, cv_skills).slug)
        elif entry == "skills":
            for sk in missing_skills:
                if (rm := roadmap_for_skill(sk)) and rm.slug not in slugs:
                    slugs.append(rm.slug)
        else:
            slugs.append(entry)
    slugs = list(dict.fromkeys(slugs))[:max_roadmaps]

    # Comtor learns vocabulary, not engineering depth: beginner stage only.
    stages = ["beginner"] if domain == "comtor" else stages_for(current, level, assessed)
    items: list[dict] = []
    for slug in slugs:
        rm = ROADMAPS[slug]
        available = [s for s in stages if s in rm.stages] or ([] if rm.stages else [None])
        for stage in available:
            topics = list(rm.stages.get(stage, ())) if stage else []
            items.append(
                {
                    "id": f"rm:{slug}:{stage or 'all'}",
                    "source": "roadmap.sh",
                    "competency": competency,
                    "roadmap": slug,
                    "title": f"{rm.title} roadmap — {stage or 'overview'}",
                    "stage": stage,
                    "topics": topics,
                    "url": rm.url,
                    "projects_url": rm.projects_url,
                    "questions_url": rm.questions_url,
                    "kind": "roadmap",
                    "est_hours": float(max(4, 2 * len(topics) + 2)),
                    "skills": [
                        s for s in missing_skills if (r := roadmap_for_skill(s)) and r.slug == slug
                    ],
                }
            )
    return items

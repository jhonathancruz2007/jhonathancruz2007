"""Gera a animação da cobrinha que cresce a cada contribuição comida.

Uso: python scripts/snake.py <usuario> <pasta_de_saida>
Precisa da variável de ambiente GITHUB_TOKEN (o token padrão do GitHub Actions serve).
Com SNAKE_DEMO=1 usa dados aleatórios (para testar sem token).
"""
import json, os, random, sys, urllib.request

CELL, GAP = 12, 4
PITCH = CELL + GAP
BASE_LEN = 4      # tamanho inicial da cobrinha
MAX_LEN = 40      # tamanho máximo, para não ficar gigante
STEP = 0.07       # segundos por quadradinho
PAUSE = 25        # passos parados fora da tela antes de recomeçar

THEMES = {
    "light": dict(levels=["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
                  head="#6d28d9", body=("#8b5cf6", "#c4b5fd")),
    "dark": dict(levels=["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
                 head="#c084fc", body=("#a855f7", "#581c87")),
}
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
         "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch(user):
    if os.environ.get("SNAKE_DEMO"):
        random.seed(7)
        return [[(random.choice([0, 0, 0, 1, 2, 3, 4]) if random.random() < .45 else 0)
                 for _ in range(7)] for _ in range(53)]
    query = """query($login:String!){user(login:$login){contributionsCollection{
      contributionCalendar{weeks{contributionDays{contributionLevel weekday}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": user}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"],
                 "Content-Type": "application/json"})
    data = json.load(urllib.request.urlopen(req))
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    grid = []
    for w in weeks:
        col = [None] * 7
        for d in w["contributionDays"]:
            col[d["weekday"]] = LEVEL[d["contributionLevel"]]
        grid.append(col)
    return grid


def build_path(grid):
    """Mesmo estilo da cobrinha clássica: anda pela borda e vai até o quadradinho
    mais próximo, comendo primeiro os verdes mais claros e depois os mais escuros.
    Desvia do próprio corpo, que cresce 1 gomo a cada quadradinho comido."""
    from collections import deque
    cols = len(grid)
    inside = lambda c, r: -1 <= c <= cols and -1 <= r <= 7
    food = {(c, r): grid[c][r] for c in range(cols) for r in range(7) if grid[c][r]}
    path = [(-k, -1) for k in range(MAX_LEN + 1, 0, -1)] + [(-1, -1)]
    length = BASE_LEN

    def route(goal_fn, avoid_body=True):
        head = path[-1]
        body = set(path[-length:-1]) if avoid_body else set()
        prev, q = {head: None}, deque([head])
        while q:
            cur = q.popleft()
            if goal_fn(cur):
                steps = []
                while cur != head:
                    steps.append(cur); cur = prev[cur]
                return steps[::-1]
            for dc, dr in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                nxt = (cur[0] + dc, cur[1] + dr)
                if inside(*nxt) and nxt not in prev and nxt not in body:
                    prev[nxt] = cur; q.append(nxt)
        return None

    while food:
        level = min(food.values())
        is_goal = lambda p: food.get(p) == level
        steps = route(is_goal) or route(is_goal, avoid_body=False)
        for cell in steps:
            path.append(cell)
            if cell in food:
                del food[cell]
                length = min(length + 1, MAX_LEN)
    exit_cell = (cols, -1)
    path += route(lambda p: p == exit_cell, False) or []
    path += [(cols + k, -1) for k in range(1, MAX_LEN + PAUSE)]
    return path


def render(grid, theme):
    t = THEMES[theme]
    cols = len(grid)
    path = build_path(grid)
    n = len(path)
    total = n * STEP
    pct = lambda step: f"{step / n * 100:.3f}%"
    w, h = (cols + 2) * PITCH + GAP, 9 * PITCH + GAP

    css, cells, snake = [], [], []
    seen = set()
    grow_at = []          # passo em que cada gomo extra aparece
    for step, (c, r) in enumerate(path):
        if 0 <= c < cols and 0 <= r < 7 and grid[c][r] and (c, r) not in seen:
            seen.add((c, r))
            if BASE_LEN + len(grow_at) < MAX_LEN:
                grow_at.append(step)
            idx = f"{c}_{r}"
            css.append(f"@keyframes e{idx}{{0%,{pct(step)}{{opacity:1}}"
                       f"{pct(step + .01)},99.9%{{opacity:0}}100%{{opacity:1}}}}"
                       f".e{idx}{{animation:e{idx} {total:.2f}s linear infinite}}")

    for c in range(cols):
        for r in range(7):
            lvl = grid[c][r]
            if lvl is None:
                continue
            x, y = GAP + (c + 1) * PITCH, GAP + (r + 1) * PITCH
            cells.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{t["levels"][0]}"/>')
            if lvl:
                cells.append(f'<rect class="e{c}_{r}" x="{x}" y="{y}" width="{CELL}" height="{CELL}" '
                             f'rx="2" fill="{t["levels"][lvl]}"/>')

    frames = "".join(f"{pct(i)}{{transform:translate({GAP + (c + 1) * PITCH}px,{GAP + (r + 1) * PITCH}px)}}"
                     for i, (c, r) in enumerate(path))
    css.append(f"@keyframes mv{{{frames}100%{{transform:translate({GAP + (path[-1][0] + 1) * PITCH}px,"
               f"{GAP + (path[-1][1] + 1) * PITCH}px)}}}}")

    length = BASE_LEN + len(grow_at)
    (r1, g1, b1), (r2, g2, b2) = [tuple(int(col[i:i + 2], 16) for i in (1, 3, 5)) for col in t["body"]]
    for i in range(length - 1, -1, -1):
        k = i / max(length - 1, 1)
        color = t["head"] if i == 0 else "#%02x%02x%02x" % (
            round(r1 + (r2 - r1) * k), round(g1 + (g2 - g1) * k), round(b1 + (b2 - b1) * k))
        size = CELL if i == 0 else max(CELL - 1 - int(4 * k), 7)
        off = (CELL - size) / 2
        anim = f"mv {total:.2f}s linear {i * STEP:.2f}s infinite backwards"
        if i >= BASE_LEN:
            s = grow_at[i - BASE_LEN]
            css.append(f"@keyframes g{i}{{0%,{pct(s)}{{opacity:0}}{pct(s + .01)},99.9%{{opacity:1}}100%{{opacity:0}}}}")
            snake.append(f'<g style="animation:g{i} {total:.2f}s linear infinite">')
        snake.append(f'<g style="animation:{anim}"><rect x="{off}" y="{off}" width="{size}" height="{size}" '
                     f'rx="{size / 2.6:.1f}" fill="{color}"/></g>')
        if i >= BASE_LEN:
            snake.append("</g>")

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<style>{"".join(css)}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
            f'<clipPath id="c"><rect width="{w}" height="{h}"/></clipPath>'
            f'<g clip-path="url(#c)">{"".join(cells)}{"".join(snake)}</g></svg>')


if __name__ == "__main__":
    user, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    grid = fetch(user)
    for theme, name in (("light", "snake.svg"), ("dark", "snake-dark.svg")):
        with open(os.path.join(out, name), "w") as f:
            f.write(render(grid, theme))
    print("ok", sum(1 for col in grid for v in col if v), "dias com contribuição")

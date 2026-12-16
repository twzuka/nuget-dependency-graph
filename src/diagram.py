"""Раскладка графа по уровням и локальная отрисовка PNG."""

from collections import defaultdict
from math import ceil
from types import SimpleNamespace

from grandalf.graphs import Edge, Graph, Vertex
from grandalf.layouts import SugiyamaLayout, VertexViewer
from PIL import Image, ImageDraw, ImageFont

HEIGHT = 150
WRAP_WIDTH = 500
MARGIN = 86
MAX_PIXELS = 48_000_000
STEPS = 40
BACKGROUND = "#f6f9fc"
LINE = "#54748e"
RETURN = "#c04e34"
ROOT = ("#12466b", "#12466b", "#ffffff", "#bbdff8")
BRANCH = ("#ffffff", "#87abc6", "#163753", "#476b85")
LEAF = ("#e1f5ee", "#59af95", "#104d41", "#247361")


def name_lines(name, font):
    """Переносит длинный идентификатор по ближайшей к середине точке."""
    if font.getlength(name) <= WRAP_WIDTH or "." not in name:
        return [name]
    middle = len(name) / 2
    breaks = [i + 1 for i, char in enumerate(name) if char == "."]
    split = min(breaks, key=lambda i: abs(i - middle))
    return [name[:split], name[split:]]


def make_vertices(graph, font, small):
    """Подбирает ширину узла отдельно по имени и номеру версии."""
    vertices = {}
    for node in graph:
        lines = name_lines(node.name, font)
        width = max(small.getlength(node.version), *map(font.getlength, lines))
        vertex = Vertex(node)
        vertex.view = VertexViewer(max(140, ceil(width) + 76), HEIGHT)
        vertex.view.data = "\n".join(lines)
        vertices[node] = vertex
    return vertices


def layout_graph(graph, vertices):
    """Расставляет узлы и оставляет место для длинных рёбер."""
    routes = {}
    edges = []
    for node, children in graph.items():
        for child in children:
            if node == child:
                continue
            route = routes[node, child] = []
            edge = Edge(vertices[node], vertices[child])
            edge.view = SimpleNamespace(setpath=route.extend)
            edges.append(edge)
    network = Graph(list(vertices.values()), edges)
    layout = SugiyamaLayout(network.C[0])
    layout.dw = 24
    layout.xspace = 90
    layout.yspace = 178
    layout.init_all(roots=[next(iter(vertices.values()))])
    layout.draw()
    return routes


def canvas_bounds(vertices, routes):
    """Вычисляет границы изображения с учётом изгибов рёбер."""
    xs = [x for route in routes.values() for x, _ in route]
    bottom = 0
    for vertex in vertices.values():
        x, y = vertex.view.xy
        half = vertex.view.w / 2
        xs.extend([x - half, x + half])
        bottom = max(bottom, y + HEIGHT / 2)
    width = ceil(max(xs) - min(xs)) + 2 * MARGIN
    height = ceil(bottom) + 2 * MARGIN
    if width * height > MAX_PIXELS:
        raise ValueError("граф слишком велик для PNG, уточните framework")
    return (width, height), (MARGIN - min(xs), MARGIN)


def distribute_ports(vertices, routes):
    """Разводит стрелки по точкам подключения вдоль границы узла."""
    groups = defaultdict(list)
    for (parent, child), route in routes.items():
        direction = 1 if route[0][1] < route[-1][1] else -1
        groups[parent, direction].append((route[1][0], route, 0))
        groups[child, -direction].append((route[-2][0], route, -1))
    for (node, side), ports in groups.items():
        view = vertices[node].view
        x, y = view.xy
        step = min(86, (view.w - 46) / len(ports))
        ports.sort(key=lambda port: port[0])
        for i, (_, route, end) in enumerate(ports):
            shift = (i - (len(ports) - 1) / 2) * step
            route[end] = x + shift, y + side * HEIGHT / 2


def curve(start, finish):
    """Соединяет две точки плавной кривой с вертикальными касательными."""
    x, y = start
    dx, dy = finish[0] - x, finish[1] - y
    for i in range(STEPS + 1):
        t = i / STEPS
        yield x + dx * t * t * (3 - 2 * t), y + dy * t


def draw_edge(draw, route, offset):
    """Отмечает направление ребра и выделяет обратные связи."""
    ox, oy = offset
    points = [(x + ox, y + oy) for x, y in route]
    down = points[0][1] < points[-1][1]
    color = LINE if down else RETURN
    x, y = points[-1]
    base = y - 20 if down else y + 20
    points[-1] = (x, base)
    half = HEIGHT / 2 if down else -HEIGHT / 2
    line = []
    start = points[0]
    for cx, cy in points[1:-1]:
        line.extend(curve(start, (cx, cy - half)))
        start = cx, cy + half
    line.extend(curve(start, points[-1]))
    draw.line(line, BACKGROUND, 13)
    draw.line(line, color, 4)
    draw.polygon([(x, y), (x - 10, base), (x + 10, base)], color)


def draw_loop(draw, x, y):
    """Рисует петлю справа от узла со ссылкой на себя."""
    draw.rounded_rectangle(
        (x - 30, y - 29, x + 55, y + 29), 19, outline=RETURN, width=4
    )
    draw.polygon([(x, y + 29), (x + 18, y + 19), (x + 18, y + 39)], RETURN)


def draw_node(draw, vertex, colors, fonts, offset, loop):
    """Подписывает узел и выделяет корневой пакет и листья цветом."""
    node, view = vertex.data, vertex.view
    x = view.xy[0] + offset[0]
    y = view.xy[1] + offset[1]
    w, h = view.w / 2, HEIGHT / 2
    if loop:
        draw_loop(draw, x + w, y)
    fill, border, text, secondary = colors
    box = (x - w, y - h, x + w, y + h)
    draw.rounded_rectangle(box, 22, fill, border, 3)
    title_y = y - 20 if node.version else y
    draw.multiline_text((x, title_y), view.data, text, fonts[0],
                        anchor="mm", align="center")
    if node.version:
        ver_y = y + (42 if "\n" in view.data else 27)
        draw.text((x, ver_y), node.version, secondary, fonts[1], anchor="mm")


def render_png(graph, path):
    """Строит изображение из того же набора узлов и рёбер, что и Mermaid."""
    fonts = ImageFont.load_default(32), ImageFont.load_default(26)
    vertices = make_vertices(graph, *fonts)
    routes = layout_graph(graph, vertices)
    size, offset = canvas_bounds(vertices, routes)
    distribute_ports(vertices, routes)
    image = Image.new("RGB", size, BACKGROUND)
    draw = ImageDraw.Draw(image)
    for route in routes.values():
        draw_edge(draw, route, offset)
    root = next(iter(graph))
    for node, children in graph.items():
        colors = ROOT if node == root else BRANCH if children else LEAF
        draw_node(draw, vertices[node], colors, fonts, offset, node in children)
    image.resize(tuple(round(v * 0.75) for v in size),
                 Image.Resampling.LANCZOS).save(path, "PNG")

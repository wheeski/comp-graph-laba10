import math
import tkinter as tk
from tkinter import ttk, messagebox


def average(points):
    return tuple(sum(p[c] for p in points)/len(points) for c in range(3))


def rounded(point, digits=6):
    return tuple(round(v, digits) for v in point)


def casteljau(points, t):
    levels = [[tuple(p) for p in points]]
    while len(levels[-1]) > 1:
        p = levels[-1]
        levels.append([tuple((1-t)*a+t*b for a, b in zip(left, right))
                       for left, right in zip(p, p[1:])])
    return levels


def split_bezier(points, t):
    levels = casteljau(points, t)
    return [p[0] for p in levels], [p[-1] for p in levels[::-1]]


def subdivide_curve(points, t, depth):
    pieces = [[tuple(p) for p in points]]
    for _ in range(depth):
        pieces = [part for p in pieces for part in split_bezier(p, t)]
    return pieces


def bezier_segments(points, degree):
    if len(points) < degree+1:
        raise ValueError(f"Для кривой Безье степени {degree} нужны хотя бы {degree+1} точки")
    segments = []
    for i in range(0, len(points)-1, degree):
        part = [tuple(point) for point in points[i:i+degree+1]]
        while len(part) < degree+1:
            n = len(part)-1
            part = [part[0]] + [tuple(j/(n+1)*a+(1-j/(n+1))*b
                                      for a, b in zip(part[j-1], part[j]))
                                  for j in range(1, n+1)] + [part[-1]]
        segments.append(part)
    return segments


def cubic_segments(points):
    return bezier_segments(points, 3)


def chaikin_step(points):
    result = []
    for a, b in zip(points, points[1:]):
        result.append(tuple(.75*x+.25*y for x, y in zip(a, b)))
        result.append(tuple(.25*x+.75*y for x, y in zip(a, b)))
    return result


def bernstein(degree, values):
    return [[math.comb(degree, i)*t**i*(1-t)**(degree-i)
             for i in range(degree+1)] for t in values]


def surface_point(control, bu, bv):
    return tuple(sum(bu[i]*bv[j]*control[i][j][c]
                     for i in range(len(control)) for j in range(len(control[0])))
                 for c in range(3))


def bezier_surface(control, divisions):
    t = [i/divisions for i in range(divisions+1)]
    bu = bernstein(len(control)-1, t)
    bv = bernstein(len(control[0])-1, t)
    return [[surface_point(control, u, v) for v in bv] for u in bu]


def vertex_fan(vertex, ring, faces, edges):
    if not ring:
        raise ValueError(f"Вершина {vertex} не используется ни одной гранью")
    starts = []
    boundary_count = 0
    for fi in ring:
        face = faces[fi]
        i = face.index(vertex)
        for neighbor in (face[i-1], face[(i+1) % len(face)]):
            if len(edges[tuple(sorted((vertex, neighbor)))]) == 1:
                boundary_count += 1
        following = face[(i+1) % len(face)]
        if len(edges[tuple(sorted((vertex, following)))]) == 1:
            starts.append(fi)
    if boundary_count not in (0, 2) or (boundary_count == 2 and len(starts) != 1):
        raise ValueError(f"Вершина {vertex}: грани должны образовывать один веер")
    start = starts[0] if starts else ring[0]
    current, ordered, seen = start, [], set()
    while current not in seen:
        seen.add(current)
        ordered.append(current)
        face = faces[current]
        previous = face[(face.index(vertex)-1) % len(face)]
        uses = edges[tuple(sorted((previous, vertex)))]
        if len(uses) == 1:
            current = None
            break
        current = next(fi for fi, _, _ in uses if fi != current)
    if len(seen) != len(ring) or (not starts and current != start) or (starts and current is not None):
        raise ValueError(f"Вершина {vertex}: несвязный веер граней")
    return ordered


def mesh_topology(vertices, faces):
    if not faces:
        raise ValueError("Задайте хотя бы одну грань")
    edges = {}
    incident = [[] for _ in vertices]
    for fi, face in enumerate(faces):
        if len(face) < 3 or len(set(face)) != len(face):
            raise ValueError(f"Грань {fi}: нужно не менее трех различных индексов")
        if any(v < 0 or v >= len(vertices) for v in face):
            raise ValueError(f"Грань {fi}: индекс вершины вне диапазона")
        for i, a in enumerate(face):
            b = face[(i+1) % len(face)]
            edges.setdefault(tuple(sorted((a, b))), []).append((fi, a, b))
            incident[a].append(fi)
    for uses in edges.values():
        if len(uses) > 2 or (len(uses) == 2 and uses[0][1:] != uses[1][1:][::-1]):
            raise ValueError("Ребро может принадлежать одной или двум граням; обход соседних граней должен быть противоположным")
    for vertex, ring in enumerate(incident):
        vertex_fan(vertex, ring, faces, edges)
    return edges, incident


def doo_sabin(vertices, faces):
    edges, incident = mesh_topology(vertices, faces)
    new, ids, details = [], {}, []
    result_faces = []
    for fi, face in enumerate(faces):
        center = average([vertices[v] for v in face])
        new_face = []
        for i, v in enumerate(face):
            p = vertices[v]
            before = average([p, vertices[face[i-1]]])
            after = average([p, vertices[face[(i+1) % len(face)]]])
            point = average([p, before, after, center])
            ids[fi, v] = len(new)
            new_face.append(len(new))
            new.append(point)
            details.append((fi, v, center, before, after, point))
        result_faces.append(new_face)
    for uses in edges.values():
        if len(uses) == 1:
            continue
        (f, u, v), (g, _, _) = uses
        result_faces.append([ids[f, v], ids[f, u], ids[g, u], ids[g, v]])
    for v, ring in enumerate(incident):
        ordered = vertex_fan(v, ring, faces, edges)
        if len(ordered) >= 3:
            result_faces.append([ids[fi, v] for fi in ordered])
    return new, result_faces, details


def grid_lines(grid):
    return list(grid) + [list(column) for column in zip(*grid)]


def mesh_lines(vertices, faces):
    edges = {tuple(sorted((a, f[(i+1) % len(f)]))) for f in faces for i, a in enumerate(f)}
    return [[vertices[a], vertices[b]] for a, b in sorted(edges)]


def number_field(parent, label, variable, limits, command):
    row = tk.Frame(parent)
    row.pack(anchor=tk.W, pady=3)
    tk.Label(row, text=label).pack(side=tk.LEFT)
    entry = tk.Entry(row, textvariable=variable, width=7)
    entry.pack(side=tk.LEFT, padx=5)
    tk.Label(row, text=limits).pack(side=tk.LEFT)
    entry.bind("<Return>", lambda _: command())
    return entry


def read_number(variable, label, low, high, integer=False):
    try:
        text = str(variable.get()).strip().replace(",", ".")
        value = int(text) if integer else float(text)
    except (ValueError, tk.TclError):
        raise ValueError(f"{label}: введите {'целое число' if integer else 'число'}") from None
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label}: допустимо от {low} до {high}")
    return value


class CoordinateTable(tk.Frame):
    """Таблица с редактированием ячеек двойным щелчком."""
    def __init__(self, parent, headings, height=10):
        super().__init__(parent)
        self.tree = ttk.Treeview(self, columns=list(range(len(headings))), show="headings", height=height)
        for i, heading in enumerate(headings):
            self.tree.heading(i, text=heading)
            self.tree.column(i, width=110 if i else 80, anchor=tk.CENTER)
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.editor = None
        self.active_cell = None
        self.tree.bind("<Double-1>", self.edit_cell)
        self.tree.bind("<Return>", self.edit_cell)

    def commit(self):
        if self.editor is not None:
            item, column = self.active_cell
            value = self.editor.get()
            self.tree.set(item, column, value)
            self.editor.destroy()
            self.editor = None
            self.active_cell = None

    def edit_cell(self, event):
        self.commit()
        if event.keysym == "Return":
            selected = self.tree.selection()
            if not selected:
                return
            item, column = selected[0], "#2"
        else:
            item, column = self.tree.identify_row(event.y), self.tree.identify_column(event.x)
        if not item or column in ("#0", "#1", ""):
            return
        box = self.tree.bbox(item, column)
        if not box:
            return
        self.active_cell = item, column
        self.editor = tk.Entry(self.tree, justify=tk.CENTER)
        self.editor.insert(0, self.tree.set(item, column))
        self.editor.place(x=box[0], y=box[1], width=box[2], height=box[3])
        self.editor.focus_set()
        self.editor.select_range(0, tk.END)
        self.editor.bind("<Return>", lambda _: self.commit())
        self.editor.bind("<FocusOut>", lambda _: self.commit())
        self.editor.bind("<Escape>", lambda _: self.cancel())

    def cancel(self):
        if self.editor is not None:
            self.editor.destroy()
            self.editor = None
            self.active_cell = None

    def rows(self):
        self.commit()
        return [list(self.tree.item(item, "values")) for item in self.tree.get_children()]

    def replace(self, rows):
        self.commit()
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", tk.END, values=row)


class CurvePanel:
    def __init__(self, root, kind="cubic"):
        self.root = root
        self.kind = kind
        self.control_points = [(120, 360), (260, 100), (540, 460), (740, 180)]
        if self.kind == "quadratic":
            self.control_points = [(120, 360), (420, 80), (740, 360)]
        self.bezier_curve_points = []
        self.curve_paths = []
        self.current_step = 0
        self.t_value = .5
        self.refined = []
        self.build_mode = None
        self.adding_point = False
        self.depth_value = 6
        self.t_var = tk.StringVar(value="0.5")
        self.depth_var = tk.StringVar(value="6")
        toolbar = tk.Frame(root)
        toolbar.pack(side=tk.TOP, fill=tk.X, pady=4)
        control = tk.Frame(toolbar)
        control.pack(fill=tk.X, padx=10)
        control.columnconfigure(1, weight=1)
        parameters = tk.Frame(control, padx=10)
        parameters.grid(row=0, column=0, rowspan=2, sticky="nw")
        if self.kind != "chaikin":
            number_field(parameters, "Параметр t:", self.t_var, "0–1", self.apply_parameters)
        number_field(parameters, "Разбиений:", self.depth_var, "целое, 0–8", self.apply_parameters)
        tk.Button(parameters, text="Применить", command=self.apply_parameters).pack(anchor=tk.W, pady=3)
        actions = tk.Frame(control, padx=10)
        actions.grid(row=1, column=1, sticky="s", padx=10, pady=(4, 0))
        for text, command in (("Следующий шаг", self.next_bezier_step),
                              ("Сброс построения", self.reset_curve)):
            tk.Button(actions, text=text, command=command).pack(side=tk.LEFT, padx=3, pady=2)
        points = tk.Frame(control, padx=10)
        points.grid(row=0, column=2, sticky="ne")
        for text, command in (("Добавить точку", self.start_add_point),
                              ("Удалить последнюю", self.remove_last_point),
                              ("Очистить все точки", self.clear_all_points)):
            tk.Button(points, text=text, command=command).pack(fill=tk.X, pady=2)
        display = tk.Frame(control, padx=10)
        display.grid(row=1, column=2, sticky="se", pady=(4, 0))
        self.show_intermediate_var = tk.BooleanVar(value=True)
        self.show_control_var = tk.BooleanVar(value=True)
        tk.Checkbutton(display, text="Показывать уточнённый полигон", variable=self.show_intermediate_var,
                       command=self.redraw_all).pack(anchor=tk.W)
        tk.Checkbutton(display, text="Показывать контрольные точки", variable=self.show_control_var,
                       command=self.redraw_all).pack(anchor=tk.W)
        self.status = tk.Label(control, text="Шаг: 0 из 6", fg="#005a9c", wraplength=400)
        self.status.grid(row=2, column=1, pady=(4, 0))
        right = tk.Frame(root)
        right.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        self.canvas = tk.Canvas(right, bg="white", width=800, height=700)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Button-1>", self.canvas_click)
        self.draw_control_points()

    def segments(self):
        try:
            if self.kind == "chaikin":
                if len(self.control_points) < 2:
                    raise ValueError("Для кривой Чайкина нужны хотя бы две точки")
                return [list(self.control_points)]
            return bezier_segments(self.control_points, 2 if self.kind == "quadratic" else 3)
        except ValueError as error:
            messagebox.showwarning("Количество точек", str(error))
            return []

    def reset_curve(self):
        self.current_step = 0
        self.build_mode = None
        self.redraw_all()

    def read_parameters(self):
        try:
            t = read_number(self.t_var, "Параметр t", 0, 1) if self.kind != "chaikin" else .25
            depth = read_number(self.depth_var, "Число разбиений", 0, 8, integer=True)
        except ValueError as error:
            messagebox.showerror("Ошибка ввода", str(error))
            return False
        self.t_value, self.depth_value = t, depth
        self.current_step = min(self.current_step, depth)
        return True

    def apply_parameters(self):
        if self.read_parameters():
            self.redraw_all()

    def next_bezier_step(self):
        if not self.read_parameters() or not self.segments():
            return
        self.current_step = min(self.current_step+1, self.depth_value)
        self.build_mode = "step"
        self.redraw_all()

    def add_point(self, event):
        self.control_points.append((event.x, event.y))
        self.build_mode = None
        self.current_step = 0
        self.cancel_add_point()
        self.redraw_all()

    def remove_last_point(self):
        self.cancel_add_point()
        if self.control_points:
            self.control_points.pop()
        self.build_mode = None
        self.current_step = 0
        self.redraw_all()

    def clear_all_points(self):
        self.cancel_add_point()
        self.control_points.clear()
        self.refined.clear()
        self.build_mode = None
        self.current_step = 0
        self.redraw_all()

    def canvas_click(self, event):
        pass

    def update_status(self):
        if self.adding_point:
            text = "Щёлкните по белому полю, чтобы добавить точку. Esc — отмена."
        else:
            text = f"Шаг: {self.current_step} из {self.depth_value}"
        self.status.configure(text=text)

    def redraw_all(self):
        self.update_status()
        self.canvas.delete("all")
        self.bezier_curve_points = []
        self.curve_paths = []
        self.refined = []
        self.draw_control_points()
        if self.build_mode and self.kind == "chaikin":
            curve = list(self.control_points)
            for _ in range(self.current_step):
                curve = chaikin_step(curve)
            self.curve_paths = [curve]
            self.bezier_curve_points = curve
            self.refined = list(curve)
            if self.show_intermediate_var.get():
                self.draw_polygon(curve, "gray", 2)
            self.draw_bezier_curve()
        elif self.build_mode:
            segments = bezier_segments(self.control_points, 2 if self.kind == "quadratic" else 3)
            depth = self.current_step
            for number, segment in enumerate(segments):
                pieces = [segment]
                for step in range(depth):
                    refined = []
                    for index, piece in enumerate(pieces):
                        left, right = split_bezier(piece, self.t_value)
                        refined.extend((left, right))
                    pieces = refined
                # Только точки, полученные выполненными разбиениями; готовая
                # аналитическая кривая в пошаговом режиме не подставляется.
                curve = [piece[0] for piece in pieces]+[pieces[-1][-1]]
                self.curve_paths.append(curve)
                self.bezier_curve_points.extend(curve)
                self.refined.extend(p for piece in pieces for p in piece)
                if self.show_intermediate_var.get():
                    for piece in pieces:
                        self.draw_polygon(piece, "gray", 2)
            self.draw_bezier_curve()
        if self.adding_point:
            self.draw_add_hint()

    def draw_polygon(self, points, color, radius, connect=True):
        if connect and len(points) > 1:
            self.canvas.create_line(*[v for point in points for v in point], fill=color)
        for x, y in points:
            self.canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill=color, outline=color)


    def cubic_bezier(self, p0, p1, p2, p3, t):
        x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1]
        return (x, y)

    def draw_bezier_curve(self):
        # Участки рисуются независимо: между разными кривыми нет
        # отрезков, не принадлежащих результату разбиения Безье.
        for path in self.curve_paths:
            if len(path) >= 2:
                self.canvas.create_line(*[v for point in path for v in point],
                                        fill="#7CFC00", width=2, tags="bezier_curve")

    def draw_add_hint(self):
        self.canvas.delete("add_hint")
        self.canvas.create_text(15, 15, anchor="nw",
                                text="Щёлкните по белому полю, чтобы добавить точку. Esc — отмена.",
                                fill="#005a9c", font=("Arial", 12, "bold"),
                                width=max(100, self.canvas.winfo_width()-30), tags="add_hint")

    def start_add_point(self):
        self.adding_point = True
        self.update_status()
        self.draw_add_hint()
        self.canvas.configure(cursor="crosshair")
        self.canvas.bind("<Button-1>", self.add_point)
        self.root.winfo_toplevel().bind("<Escape>", self.cancel_add_point)

    def cancel_add_point(self, event=None):
        self.adding_point = False
        self.update_status()
        self.canvas.delete("add_hint")
        self.canvas.configure(cursor="")
        self.canvas.bind("<Button-1>", self.canvas_click)
        self.root.winfo_toplevel().unbind("<Escape>")

    def draw_control_points(self):
        if not self.show_control_var.get():
            return

        self.canvas.delete("control_points")

        for i, (x, y) in enumerate(self.control_points):
            # Рисуем точку
            self.canvas.create_oval(x - 5, y - 5, x + 5, y + 5,
                                    fill="black", outline="black", tags="control_points")

            # Подписываем точку
            self.canvas.create_text(x, y - 15, text=f"P{i}",
                                    fill="black", tags="control_points")

        # Соединяем точки линиями
        if len(self.control_points) >= 2:
            for i in range(len(self.control_points) - 1):
                x1, y1 = self.control_points[i]
                x2, y2 = self.control_points[i + 1]
                self.canvas.create_line(x1, y1, x2, y2,
                                        fill="black", dash=(2, 2), tags="control_points")


class SurfacePanel:
    def __init__(self, root, kind):
        self.root, self.kind = root, kind
        self.vertices, self.faces, self.control = [], [], []
        self.result, self.result_faces = [], []
        self.level = 0
        self.target_level = 2
        self.divisions = tk.StringVar(value="8")
        self.iterations = tk.StringVar(value="2")
        self.show_control = tk.BooleanVar(value=True)
        self.show_refined = tk.BooleanVar(value=True)
        self.yaw = tk.StringVar(value="25")
        self.pitch = tk.StringVar(value="40")
        self.view_yaw, self.view_pitch = 25, 40
        toolbar = tk.Frame(root)
        toolbar.pack(side=tk.TOP, fill=tk.X, pady=4)
        control = tk.Frame(toolbar)
        control.pack(fill=tk.X, padx=10)
        control.columnconfigure(1, weight=1)
        parameters = tk.Frame(control, padx=8)
        parameters.grid(row=0, column=0, rowspan=2, sticky="nw")
        if kind == "bezier":
            number_field(parameters, "Делений u/v:", self.divisions, "целое, 1–32", self.apply_parameters)
        number_field(parameters, "Уточнений:", self.iterations, "целое, 0–4", self.apply_parameters)
        if kind == "bezier":
            tk.Label(parameters, text="После уточнений: делений ≤ 128").pack(anchor=tk.W)
        tk.Button(parameters, text="Применить", command=self.apply_parameters).pack(anchor=tk.W, pady=3)
        actions = tk.Frame(control, padx=8)
        actions.grid(row=1, column=1, sticky="s", padx=10, pady=(4, 0))
        for text, command in (("Следующий шаг", self.next_step),
                              ("Сброс построения", self.reset)):
            tk.Button(actions, text=text, command=command).pack(side=tk.LEFT, padx=3, pady=2)
        points = tk.Frame(control, padx=8)
        points.grid(row=0, column=2, sticky="ne")
        for text, command in (("Изменить точки" if kind == "bezier" else "Изменить вершины и грани", self.edit),
                              ("Загрузить пример", self.example), ("Очистить все точки", self.clear)):
            tk.Button(points, text=text, command=command).pack(fill=tk.X, pady=2)
        display = tk.Frame(control, padx=8)
        display.grid(row=1, column=2, sticky="se", pady=(4, 0))
        tk.Checkbutton(display, text="Показывать контрольные точки", variable=self.show_control,
                       command=self.draw).pack(anchor=tk.W)
        tk.Checkbutton(display, text="Показывать уточнённые вершины", variable=self.show_refined,
                       command=self.draw).pack(anchor=tk.W)
        number_field(display, "Поворот:", self.yaw, "−180…180°", self.apply_view)
        number_field(display, "Наклон:", self.pitch, "0–90°", self.apply_view)
        tk.Button(display, text="Применить", command=self.apply_view).pack(anchor=tk.W, pady=3)
        self.info = tk.Label(control, fg="#005a9c")
        self.info.grid(row=2, column=1, pady=(4, 0))
        right = tk.Frame(root)
        right.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        self.canvas = tk.Canvas(right, bg="white", width=800, height=700)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.example()

    def example(self):
        if self.kind == "bezier":
            self.control = [[(i-1.5, j-1.5, 2 if i in (1, 2) and j in (1, 2) else 0)
                             for j in range(4)] for i in range(4)]
            self.vertices = [p for row in self.control for p in row]
        else:
            self.vertices = [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                             (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
            self.faces = [[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
        self.reset()

    def clear(self):
        self.control, self.vertices, self.faces = [], [], []
        self.reset()

    def reset(self):
        self.level = 0
        self.result, self.result_faces = [], []
        self.update_status()
        self.draw()

    def update_status(self):
        self.info.configure(text=f"Шаг: {self.level} из {self.target_level}")

    def read_parameters(self):
        try:
            iterations = read_number(self.iterations, "Количество уточнений", 0, 4, integer=True)
            divisions = read_number(self.divisions, "Начальное число делений", 1, 32, integer=True) if self.kind == "bezier" else 1
            yaw = read_number(self.yaw, "Поворот", -180, 180)
            pitch = read_number(self.pitch, "Наклон", 0, 90)
            if self.kind == "bezier" and divisions*2**iterations > 128:
                raise ValueError("Начальное число делений × 2^уточнений должно быть не больше 128")
        except ValueError as error:
            messagebox.showerror("Ошибка ввода", str(error))
            return None
        self.view_yaw, self.view_pitch = yaw, pitch
        self.target_level = iterations
        return iterations, divisions

    def apply_view(self):
        if self.read_parameters() is not None:
            self.reset()

    def apply_parameters(self):
        values = self.read_parameters()
        if values is not None:
            if self.result:
                self.build(min(self.level, values[0]))
            else:
                self.update_status()
                self.draw()

    def next_step(self):
        values = self.read_parameters()
        if values is not None:
            self.build(min(self.level+1, values[0]))

    def build(self, level):
        try:
            if not self.vertices:
                raise ValueError("Сначала задайте контрольные точки")
            if not 0 <= level <= 4:
                raise ValueError("Количество уточнений: от 0 до 4")
            if self.kind == "bezier":
                divisions = read_number(self.divisions, "Начальное число делений", 1, 32, integer=True)
                if not 1 <= divisions <= 32 or divisions*2**level > 128:
                    raise ValueError("Начальных делений: 1–32; после уточнения — не больше 128")
                n = divisions*2**level
                result = bezier_surface(self.control, n)
                result_faces = []
                count = (n+1)**2
            else:
                result, result_faces = self.vertices, self.faces
                for step in range(level):
                    if sum(map(len, result_faces)) > 30000:
                        raise ValueError("Слишком много вершин для следующего шага")
                    result, result_faces, details = doo_sabin(result, result_faces)
                count = len(result)
            self.result, self.result_faces = result, result_faces
            self.level = level
            self.update_status()
            self.draw()
        except (ValueError, tk.TclError) as error:
            messagebox.showerror("Ошибка", str(error))

    def edit(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Редактирование вершин")
        dialog.geometry("760x650")
        dialog.minsize(620, 480)
        tk.Label(dialog, text="Двойной щелчок по ячейке — изменить значение. Enter — сохранить ячейку.").pack(padx=10, pady=8)
        table = CoordinateTable(dialog, ("Вершина", "X", "Y", "Z"))
        table.pack(fill=tk.BOTH, expand=True, padx=10)
        tools = tk.Frame(dialog)
        tools.pack(fill=tk.X, padx=10, pady=6)
        shape = [len(self.control) or 2, len(self.control[0]) if self.control else 2]
        if self.kind == "bezier":
            source = self.control or [[(0, 0, 0) for _ in range(2)] for _ in range(2)]
            table.replace([(f"{i}, {j}", *point) for i, row in enumerate(source) for j, point in enumerate(row)])
            def resize(axis, delta):
                rows = table.rows()
                if shape[axis]+delta < 2:
                    messagebox.showwarning("Размер сетки", "Минимальный размер сетки — 2×2", parent=dialog)
                    return
                old = {(i, j): rows[i*shape[1]+j][1:] for i in range(shape[0]) for j in range(shape[1])}
                shape[axis] += delta
                table.replace([(f"{i}, {j}", *old.get((i, j), (0, 0, 0)))
                               for i in range(shape[0]) for j in range(shape[1])])
                size_label.configure(text=f"Сетка: {shape[0]}×{shape[1]}")
            for text, axis, delta in (("+ ряд", 0, 1), ("− ряд", 0, -1), ("+ столбец", 1, 1), ("− столбец", 1, -1)):
                tk.Button(tools, text=text, command=lambda a=axis, d=delta: resize(a, d)).pack(side=tk.LEFT, padx=3)
            size_label = tk.Label(tools, text=f"Сетка: {shape[0]}×{shape[1]}")
            size_label.pack(side=tk.LEFT, padx=12)
            face_table = None
        else:
            table.replace([(i, *point) for i, point in enumerate(self.vertices)])
            tk.Label(dialog, text="Грани: индексы вершин через пробел в порядке обхода, нумерация с 0.").pack(pady=5)
            face_table = CoordinateTable(dialog, ("Грань", "Индексы вершин"), height=6)
            face_table.tree.column(1, width=500)
            face_table.pack(fill=tk.BOTH, expand=True, padx=10)
            face_table.replace([(i, " ".join(map(str, face))) for i, face in enumerate(self.faces)])
            def add_vertex():
                rows = table.rows()
                table.tree.insert("", tk.END, values=(len(rows), 0, 0, 0))
                item = table.tree.get_children()[-1]
                table.tree.selection_set(item)
                table.tree.see(item)
            def delete_vertex():
                selected = table.tree.selection()
                if not selected:
                    return
                rows = table.rows()
                index = list(table.tree.get_children()).index(selected[0])
                try:
                    faces = [[int(v) for v in row[1].split()] for row in face_table.rows()]
                    if any(index in face for face in faces):
                        raise ValueError("Вершина используется в гранях. Сначала измените или удалите эти грани.")
                except ValueError as error:
                    messagebox.showerror("Удаление вершины", str(error), parent=dialog)
                    return
                rows.pop(index)
                table.replace([(i, *row[1:]) for i, row in enumerate(rows)])
                face_table.replace([(i, " ".join(str(v-(v>index)) for v in face)) for i, face in enumerate(faces)])
            tk.Button(tools, text="Добавить вершину", command=add_vertex).pack(side=tk.LEFT, padx=3)
            tk.Button(tools, text="Удалить выбранную", command=delete_vertex).pack(side=tk.LEFT, padx=3)
            face_tools = tk.Frame(dialog)
            face_tools.pack(fill=tk.X, padx=10, pady=6)
            def add_face():
                face_table.commit()
                item = face_table.tree.insert("", tk.END, values=(len(face_table.tree.get_children()), ""))
                face_table.tree.selection_set(item)
                face_table.tree.see(item)
            def delete_face():
                face_table.commit()
                for item in face_table.tree.selection():
                    face_table.tree.delete(item)
                face_table.replace([(i, row[1]) for i, row in enumerate(face_table.rows())])
            tk.Button(face_tools, text="Добавить грань", command=add_face).pack(side=tk.LEFT, padx=3)
            tk.Button(face_tools, text="Удалить выбранные грани", command=delete_face).pack(side=tk.LEFT, padx=3)
        def save():
            try:
                vertices = []
                for row in table.rows():
                    try:
                        point = tuple(float(str(value).replace(",", ".")) for value in row[1:])
                        if len(point) != 3 or not all(math.isfinite(v) and abs(v) <= 1e6 for v in point):
                            raise ValueError
                    except ValueError:
                        raise ValueError(f"Вершина {row[0]}: X, Y, Z должны быть конечными числами с модулем до 10⁶") from None
                    vertices.append(point)
                if self.kind == "bezier":
                    control = [vertices[i*shape[1]:(i+1)*shape[1]] for i in range(shape[0])]
                    self.control, self.vertices = control, vertices
                else:
                    faces = [[int(v) for v in row[1].split()] for row in face_table.rows()]
                    if len(vertices) < 3 or not faces:
                        raise ValueError("Нужно хотя бы 3 вершины и 1 грань")
                    mesh_topology(vertices, faces)
                    self.vertices, self.faces = vertices, faces
                self.reset()
                dialog.destroy()
            except ValueError as error:
                messagebox.showerror("Ошибка", str(error), parent=dialog)
        footer = tk.Frame(dialog)
        footer.pack(pady=8)
        tk.Button(footer, text="Применить", command=save).pack(side=tk.LEFT, padx=5)
        tk.Button(footer, text="Отмена", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
        dialog.transient(self.root.winfo_toplevel())
        dialog.grab_set()

    def draw(self):
        if not hasattr(self, "canvas"):
            return
        c = self.canvas
        c.delete("all")
        if not self.vertices:
            return
        yaw, pitch = math.radians(self.view_yaw), math.radians(self.view_pitch)
        cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
        def project(p):
            x, y, z = p
            return cy*x-sy*y, cp*(sy*x+cy*y)-sp*z
        points = ([p for row in self.result for p in row] if self.kind == "bezier" else self.result)
        all_points = [project(p) for p in self.vertices+points]
        xmin, xmax = min(p[0] for p in all_points), max(p[0] for p in all_points)
        ymin, ymax = min(p[1] for p in all_points), max(p[1] for p in all_points)
        w, h = max(100, c.winfo_width()), max(100, c.winfo_height())
        scale = min((w-80)/max(xmax-xmin, .1), (h-80)/max(ymax-ymin, .1))
        def screen(p):
            x, y = project(p)
            return w/2+(x-(xmin+xmax)/2)*scale, h/2-(y-(ymin+ymax)/2)*scale
        def draw_lines(lines, color, dash=None):
            for line in lines:
                c.create_line(*[v for p in line for v in screen(p)], fill=color, dash=dash)
        def dots(data, color, radius):
            for p in data:
                x, y = screen(p)
                c.create_oval(x-radius, y-radius, x+radius, y+radius, fill=color, outline=color)
        if self.show_control.get():
            source_lines = grid_lines(self.control) if self.kind == "bezier" else mesh_lines(self.vertices, self.faces)
            draw_lines(source_lines, "black", (2, 2))
            dots(self.vertices, "black", 4)
        if self.result:
            result_lines = grid_lines(self.result) if self.kind == "bezier" else mesh_lines(self.result, self.result_faces)
            draw_lines(result_lines, "#7CFC00")
            if self.show_refined.get():
                dots(points, "gray", 2)




if __name__ == "__main__":
    root = tk.Tk()
    root.title("Лабораторные 10 и 12 — кривые и поверхности")
    root.geometry("1280x900")
    notebook = ttk.Notebook(root)
    notebook.pack(fill=tk.BOTH, expand=True)
    for title, kind in (("Квадратичная Безье", "quadratic"),
                        ("Кубическая Безье", "cubic"),
                        ("Кривая Чайкина", "chaikin"),
                        ("Поверхность Безье", "bezier"),
                        ("Поверхность Ду–Сабина", "doo")):
        frame = tk.Frame(notebook)
        notebook.add(frame, text=title)
        if kind in ("quadratic", "cubic", "chaikin"):
            CurvePanel(frame, kind)
        else:
            SurfacePanel(frame, kind)
    root.mainloop()

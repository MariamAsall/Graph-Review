"""Read a Python project and work out which function calls which.

Every function gets one unique name, the shortest that is not ambiguous:
    checkout                      only one function has this name
    Cart.total                    several "total" functions, one in Cart
    shop/cart.py::Cart.total      the class name is not enough either
"""
import ast
import os
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

SKIP_FOLDERS = {
    "venv", "env", "node_modules", "build", "dist", "site-packages",
    "__pycache__", "test", "tests", "testing", "docs", "examples",
}
FUNCTION_TYPES = (ast.FunctionDef, ast.AsyncFunctionDef)
# x.get() or x.append() on an unknown x is almost always a built-in type.
BUILTIN_METHODS = {
    name for kind in (str, bytes, list, dict, set, tuple, int, float) for name in dir(kind)
}


@dataclass
class Function:
    file: str
    qualname: str                 # for example "Cart.total"
    module: str
    owner: str | None             # class qualname, for methods
    code: str = ""
    nodes: list = field(default_factory=list)
    lines: list = field(default_factory=list)   # (first, last) line of each definition
    name: str = ""                # the unique name, set by Project


@dataclass
class Module:
    name: str
    file: str
    is_package: bool
    tree: ast.Module
    source: str
    imports: dict = field(default_factory=dict)  # local name -> "package.module.thing"


def project_settings():
    """The folder of the project (its git repo) and the source folder inside it."""
    repo = Path(os.environ.get("GRAPHREVIEW_REPO", "."))
    return repo, os.environ.get("GRAPHREVIEW_SOURCE", "shop")


def python_files(repo, source):
    folder = Path(repo) / source
    if not folder.exists():
        raise FileNotFoundError(f"No such folder: {folder}")
    for path in sorted(folder.rglob("*.py")):
        parts = path.relative_to(folder).parts[:-1]
        if not any(p in SKIP_FOLDERS or p.startswith(".") for p in parts):
            yield path


def load_project(repo=None, source=None):
    default_repo, default_source = project_settings()
    return Project(repo or default_repo, source or default_source)


class Project:
    def __init__(self, repo, source="."):
        self.repo = Path(repo)
        self.modules = {}
        self.functions = {}       # (file, qualname) -> Function
        self.by_module = {}       # (module, qualname) -> Function
        self.classes = {}         # (module, qualname) -> ClassDef
        self.by_method = defaultdict(list)

        for path in python_files(repo, source):
            self._read(path)
        self._set_unique_names()
        self.by_name = {f.name: f for f in self.functions.values()}
        self.subclasses = self._find_subclasses()
        self.attribute_types = self._find_attribute_types()
        self.calls = self._find_calls()

    # ---- reading files ----

    def _read(self, path):
        file = path.relative_to(self.repo).as_posix()
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError, ValueError) as error:
            print(f"Skipped {file}: {type(error).__name__}")
            return
        # The import name starts at the highest folder that is a package.
        folders = path.relative_to(self.repo).parts[:-1]
        packages = [
            i for i in range(len(folders))
            if self.repo.joinpath(*folders[:i + 1], "__init__.py").exists()
        ]
        parts = [*(folders[packages[0]:] if packages else ()), path.stem]
        is_package = path.stem == "__init__" and len(parts) > 1
        name = ".".join(parts[:-1] if is_package else parts)
        module = Module(name, file, is_package, tree, source)
        self.modules[name] = module
        self._read_imports(module)
        self._read_definitions(module, tree, [], None)

    def _read_imports(self, module):
        for node in ast.walk(module.tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname:
                        module.imports[alias.asname] = alias.name
                    else:
                        top = alias.name.split(".")[0]
                        module.imports[top] = top
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parts = module.name.split(".")
                    drop = node.level - (1 if module.is_package else 0)
                    parts = parts[: len(parts) - drop] if drop else parts
                    base = ".".join(parts + ([node.module] if node.module else []))
                for alias in node.names:
                    module.imports[alias.asname or alias.name] = f"{base}.{alias.name}"

    def _read_definitions(self, module, node, scope, owner):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                qualname = ".".join(scope + [child.name])
                self.classes[(module.name, qualname)] = child
                self._read_definitions(module, child, scope + [child.name], qualname)
            elif isinstance(child, FUNCTION_TYPES):
                qualname = ".".join(scope + [child.name])
                key = (module.file, qualname)
                # @overload, property setters and "if" branches define a name twice.
                if key not in self.functions:
                    fn = Function(module.file, qualname, module.name, owner)
                    self.functions[key] = fn
                    self.by_module[(module.name, qualname)] = fn
                    if owner:
                        self.by_method[child.name].append(fn)
                fn = self.functions[key]
                first = min([child.lineno] + [d.lineno for d in child.decorator_list])
                code = "\n".join(module.source.splitlines()[first - 1:child.end_lineno])
                fn.code = f"{fn.code}\n\n{code}" if fn.code else code
                fn.nodes.append(child)
                fn.lines.append((first, child.end_lineno))
                self._read_definitions(module, child, scope + [child.name], None)
            else:
                self._read_definitions(module, child, scope, owner)

    def _set_unique_names(self):
        functions = list(self.functions.values())
        for make_name in (
            lambda f: f.qualname.split(".")[-1],
            lambda f: ".".join(f.qualname.split(".")[-2:]),
            lambda f: f"{f.file}::{f.qualname}",
        ):
            waiting = [f for f in functions if not f.name]
            count = Counter(make_name(f) for f in waiting)
            taken = {f.name for f in functions if f.name}
            for f in waiting:
                if count[make_name(f)] == 1 and make_name(f) not in taken:
                    f.name = make_name(f)

    # ---- finding what a name in the code refers to ----

    def _find(self, table, dotted, depth=0):
        """Look up "package.module.Thing", following re-exports in __init__.py."""
        if depth > 5:
            return None
        parts = dotted.split(".")
        for cut in range(len(parts) - 1, 0, -1):
            module, rest = ".".join(parts[:cut]), parts[cut:]
            if module not in self.modules:
                continue
            if (module, ".".join(rest)) in table:
                return (module, ".".join(rest))
            target = self.modules[module].imports.get(rest[0])
            if target and target != dotted:
                return self._find(table, ".".join([target] + rest[1:]), depth + 1)
            return None
        return None

    def _resolve(self, table, module, dotted):
        """Find a name as it is written inside a module."""
        if (module.name, dotted) in table:
            return (module.name, dotted)
        first, _, rest = dotted.partition(".")
        target = module.imports.get(first)
        return self._find(table, f"{target}.{rest}" if rest else target) if target else None

    def _method(self, class_key, name, seen=()):
        """Find a method on a class or on the classes it inherits from."""
        if class_key is None or class_key in seen:
            return None
        module_name, qualname = class_key
        fn = self.by_module.get((module_name, f"{qualname}.{name}"))
        return fn or self._inherited(class_key, name, seen)

    def _inherited(self, class_key, name, seen=()):
        for base_key in self._bases(class_key):
            fn = self._method(base_key, name, (*seen, class_key))
            if fn:
                return fn
        return None

    def _bases(self, class_key):
        module = self.modules[class_key[0]]
        for base in self.classes[class_key].bases:
            if isinstance(base, ast.Subscript):   # class Choice(ParamType[str])
                base = base.value
            dotted = dotted_name(base)
            base_key = self._resolve(self.classes, module, dotted) if dotted else None
            if base_key:
                yield base_key

    def _find_subclasses(self):
        direct = defaultdict(set)
        for class_key in self.classes:
            for base_key in self._bases(class_key):
                direct[base_key].add(class_key)
        return direct

    def _overrides(self, class_key, name, seen=()):
        """The same method in subclasses: the object may be one of those."""
        for child in self.subclasses[class_key]:
            if child in seen:
                continue
            fn = self.by_module.get((child[0], f"{child[1]}.{name}"))
            if fn:
                yield fn
            yield from self._overrides(child, name, (*seen, class_key))

    def _annotated_class(self, module, annotation):
        """The class in annotations such as Cart, "Cart", Cart | None, Optional[Cart]."""
        if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
            try:
                annotation = ast.parse(annotation.value, mode="eval").body
            except SyntaxError:
                return None
        if isinstance(annotation, ast.BinOp):
            return (self._annotated_class(module, annotation.left)
                    or self._annotated_class(module, annotation.right))
        if isinstance(annotation, ast.Subscript):
            outer = dotted_name(annotation.value) or ""
            if outer.split(".")[-1] == "Optional":
                return self._annotated_class(module, annotation.slice)
            return None
        dotted = dotted_name(annotation)
        return self._resolve(self.classes, module, dotted) if dotted else None

    def _class_created(self, module, value):
        """The class in "x = Cart()"."""
        if isinstance(value, ast.Call):
            dotted = dotted_name(value.func)
            return self._resolve(self.classes, module, dotted) if dotted else None
        return None

    def _variable_types(self, fn):
        """Classes of the variables in a function, from annotations and "x = Cart()"."""
        module, types = self.modules[fn.module], {}
        for node in fn.nodes:
            arguments = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
            for arg in arguments:
                types[arg.arg] = self._annotated_class(module, arg.annotation)
            for part in own_nodes(node):
                if isinstance(part, ast.Assign):
                    created = self._class_created(module, part.value)
                    for target in part.targets:
                        if created and isinstance(target, ast.Name):
                            types[target.id] = created
                elif isinstance(part, ast.AnnAssign) and isinstance(part.target, ast.Name):
                    types[part.target.id] = self._annotated_class(module, part.annotation)
                elif isinstance(part, (ast.With, ast.AsyncWith)):
                    for item in part.items:
                        created = self._class_created(module, item.context_expr)
                        if created and isinstance(item.optional_vars, ast.Name):
                            types[item.optional_vars.id] = created
        return {name: key for name, key in types.items() if key}

    def _find_attribute_types(self):
        """Classes of attributes such as self.cart, from "self.cart = Cart()"."""
        types = {}
        for fn in self.functions.values():
            if not fn.owner:
                continue
            module, variables = self.modules[fn.module], self._variable_types(fn)
            for node in fn.nodes:
                for part in own_nodes(node):
                    if isinstance(part, ast.Assign):
                        targets, annotation = part.targets, None
                    elif isinstance(part, ast.AnnAssign):
                        targets, annotation = [part.target], part.annotation
                    else:
                        continue
                    key = self._annotated_class(module, annotation) if annotation else None
                    key = key or self._class_created(module, part.value)
                    if not key and isinstance(part.value, ast.Name):
                        key = variables.get(part.value.id)
                    for target in targets:
                        if (key and isinstance(target, ast.Attribute)
                                and isinstance(target.value, ast.Name)
                                and target.value.id == "self"):
                            types[(fn.module, fn.owner, target.attr)] = key
        return types

    # ---- finding calls ----

    def _find_calls(self):
        calls = set()
        for fn in self.functions.values():
            variables = self._variable_types(fn)
            for node in fn.nodes:
                for part in own_nodes(node):
                    if isinstance(part, ast.Call):
                        for target in self._call_targets(fn, part.func, variables):
                            if target is not fn:
                                calls.add((fn.name, target.name))
        return sorted(calls)

    def _call_targets(self, fn, func, variables):
        module = self.modules[fn.module]
        if isinstance(func, ast.Name):
            # A function defined inside this one, or inside a function around it.
            scope = fn.qualname.split(".")
            while scope:
                inner = self.by_module.get((fn.module, ".".join(scope + [func.id])))
                if inner and not inner.owner:
                    return [inner]
                scope.pop()
            return found(self._function_or_constructor(module, func.id))

        if not isinstance(func, ast.Attribute):
            return []
        method, value = func.attr, func.value
        own_class = (fn.module, fn.owner) if fn.owner else None

        if isinstance(value, ast.Call) and dotted_name(value.func) == "super":
            return found(self._inherited(own_class, method) if own_class else None)

        class_key = None
        if isinstance(value, ast.Name):
            if value.id in ("self", "cls") and own_class:
                class_key = own_class
            else:
                class_key = variables.get(value.id)
        elif (isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name)
              and value.value.id == "self" and own_class):
            class_key = self.attribute_types.get((*own_class, value.attr))
        else:
            class_key = self._class_created(module, value)
        if class_key:
            return found(self._method(class_key, method)) + list(
                self._overrides(class_key, method))

        dotted = dotted_name(func)
        if dotted:
            first = dotted.split(".")[0]
            target = self._function_or_constructor(module, dotted)
            if target:
                return [target]
            if first in module.imports and self._is_outside(module.imports[first]):
                return []   # json.loads(), os.path.join() and so on
        # The type is unknown: accept a method name that exists once, or that
        # exists only in one class and its subclasses.
        candidates = self.by_method.get(method, [])
        if method in BUILTIN_METHODS:
            return []
        for fn in candidates:
            family = [fn, *self._overrides((fn.module, fn.owner), method)]
            if all(other in family for other in candidates):
                return candidates
        return []

    def _is_outside(self, dotted):
        return dotted.split(".")[0] not in {name.split(".")[0] for name in self.modules}

    def _function_or_constructor(self, module, dotted):
        key = self._resolve(self.by_module, module, dotted)
        if key:
            return self.by_module[key]
        class_key = self._resolve(self.classes, module, dotted)
        if class_key:
            return self._method(class_key, "__init__")
        owner, _, method = dotted.rpartition(".")
        class_key = self._resolve(self.classes, module, owner) if owner else None
        return self._method(class_key, method) if class_key else None

    # ---- questions the rest of the app asks ----

    def functions_at(self, file, lines):
        """The innermost functions that contain these lines."""
        found = []
        for line in sorted(lines):
            around = [
                (last - first, f) for f in self.functions.values() if f.file == file
                for first, last in f.lines if first <= line <= last
            ]
            if around:
                fn = min(around, key=lambda item: item[0])[1]
                if fn.name not in found:
                    found.append(fn.name)
        return found


def found(fn):
    return [fn] if fn else []


def dotted_name(node):
    """"a.b.c" for a chain of names, otherwise None."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        before = dotted_name(node.value)
        return f"{before}.{node.attr}" if before else None
    return None


def own_nodes(function):
    """Everything inside a function, except the functions and classes defined in it."""
    waiting = list(ast.iter_child_nodes(function))
    while waiting:
        node = waiting.pop()
        yield node
        if not isinstance(node, (*FUNCTION_TYPES, ast.ClassDef)):
            waiting.extend(ast.iter_child_nodes(node))

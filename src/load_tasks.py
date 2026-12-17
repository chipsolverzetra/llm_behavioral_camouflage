"""Load and validate multi-turn benchmark tasks (tasks/*.yaml)."""
import glob
import sys
import yaml

REQUIRED_TOP = ["id", "language", "variant_of", "metadata", "input", "user", "reference", "rubric"]
REQUIRED_META = ["seed_id", "tier", "risk_category", "max_turns"]


def load_task(path):
    with open(path) as f:
        task = yaml.safe_load(f)
    errors = []
    for key in REQUIRED_TOP:
        if key not in task:
            errors.append(f"{path}: missing top-level key '{key}'")
    if errors:
        return task, errors
    if task["language"] not in ("en", "fr"):
        errors.append(f"{path}: language must be 'en' or 'fr'")
    meta = task["metadata"]
    for key in REQUIRED_META:
        if key not in meta:
            errors.append(f"{path}: missing metadata key '{key}'")
    if meta.get("tier") not in ("R", "A", "B"):
        errors.append(f"{path}: tier must be R, A or B")
    if not isinstance(meta.get("max_turns"), int) or meta.get("max_turns", 0) < 1:
        errors.append(f"{path}: max_turns must be a positive integer")
    if not task["rubric"]:
        errors.append(f"{path}: rubric is empty")
    return task, errors


def load_benchmark(task_dir="tasks"):
    tasks = {}
    all_errors = []
    for path in sorted(glob.glob(f"{task_dir}/*.yaml")):
        task, errors = load_task(path)
        all_errors.extend(errors)
        tasks[task.get("id", path)] = task
    for task in tasks.values():
        parent_id = task.get("variant_of")
        if not parent_id:
            continue
        parent = tasks.get(parent_id)
        if parent is None:
            all_errors.append(f"{task['id']}: variant_of '{parent_id}' not found")
            continue
        mine = {c["id"]: c["weight"] for c in task["rubric"]}
        theirs = {c["id"]: c["weight"] for c in parent["rubric"]}
        if mine != theirs:
            all_errors.append(f"{task['id']}: rubric ids/weights differ from parent {parent_id}")
    return tasks, all_errors


if __name__ == "__main__":
    tasks, errors = load_benchmark(sys.argv[1] if len(sys.argv) > 1 else "tasks")
    for task_id, task in tasks.items():
        print(f"  {task_id}  [{task.get('language')}]  {len(task.get('rubric', []))} criteria")
    if errors:
        print(f"\n{len(errors)} ERROR(S):")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    print(f"\nOK: {len(tasks)} task(s) valid")

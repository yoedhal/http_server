import requests

BASE = "http://localhost:8496"

def log_step(desc):
    print(f"\n--- {desc} ---")

def get_stack_size():
    return requests.get(f"{BASE}/calculator/stack/size")

def put_stack_arguments(args):
    return requests.put(f"{BASE}/calculator/stack/arguments", json={"arguments": args})

def post_independent(arguments, operation):
    return requests.post(f"{BASE}/calculator/independent/calculate", json={
        "arguments": arguments,
        "operation": operation
    })

def get_stack_operate(operation):
    return requests.get(f"{BASE}/calculator/stack/operate", params={"operation": operation})

def delete_stack_arguments(count):
    return requests.delete(f"{BASE}/calculator/stack/arguments", params={"count": count})

def get_history(flavor=None):
    if flavor:
        return requests.get(f"{BASE}/calculator/history", params={"flavor": flavor})
    return requests.get(f"{BASE}/calculator/history")

def get_log_level(logger_name):
    return requests.get(f"{BASE}/logs/level", params={"logger-name": logger_name})

def set_log_level(logger_name, level):
    return requests.put(f"{BASE}/logs/level", params={
        "logger-name": logger_name,
        "logger-level": level
    })

def print_response(r):
    print(f"{r.request.method} {r.url} → {r.status_code}")
    print("Response:", r.text)

if __name__ == "__main__":
    log_step("1. GET /stack/size")
    print_response(get_stack_size())

    log_step("2. PUT /stack/arguments [2,3]")
    print_response(put_stack_arguments([2, 3]))

    log_step("3. POST /independent/calculate divide(4,2)")
    print_response(post_independent([4, 2], "divide"))

    log_step("4. GET /stack/size")
    print_response(get_stack_size())

    log_step("5. PUT /logs/level stack-logger = DEBUG")
    print_response(set_log_level("stack-logger", "DEBUG"))

    log_step("6. GET /stack/size")
    print_response(get_stack_size())

    log_step("7. GET /stack/operate fact")
    print_response(get_stack_operate("fact"))

    log_step("8. GET /stack/operate minus")
    print_response(get_stack_operate("minus"))

    log_step("9. PUT /stack/arguments [8,5]")
    print_response(put_stack_arguments([8, 5]))

    log_step("10. GET /stack/operate minus")
    print_response(get_stack_operate("minus"))

    log_step("11. PUT /logs/level request-logger = DEBUG")
    print_response(set_log_level("request-logger", "DEBUG"))

    log_step("12. PUT /stack/arguments [2,3]")
    print_response(put_stack_arguments([2, 3]))

    log_step("13. GET /history (no flavor)")
    print_response(get_history())

    log_step("14. GET /stack/operate abs")
    print_response(get_stack_operate("abs"))

    log_step("15. DELETE /stack/arguments count=1")
    print_response(delete_stack_arguments(1))

    log_step("16. GET /stack/size")
    print_response(get_stack_size())

    log_step("17. GET /history flavor=STACK")
    print_response(get_history("STACK"))

from flask import Flask, Response, request, jsonify, g
from math import factorial
import logging
from logging.handlers import RotatingFileHandler
import time
import datetime
import os

if not os.path.exists("logs"):
    os.makedirs("logs")

app = Flask(__name__)
request_counter = 1
stack = []
actions = []

FORMAT = "%(levelname)s: %(message)s | request #%(_request_number)s"
DATEFMT = "%d-%m-%Y %H:%M:%S.%f"

class RequestFormatter(logging.Formatter):
    def format(self, record):
        if not hasattr(record, '_request_number'):
            record._request_number = 0

        now = datetime.datetime.fromtimestamp(record.created)
        timestamp = now.strftime("%d-%m-%Y %H:%M:%S.%f")[:-3]  # לחתוך ל־milliseconds

        formatted = super().format(record)
        return f"{timestamp} {formatted}"

def setup_logger(name, file, level=logging.INFO, to_stdout=False):
    logger = logging.getLogger(name)
    logger.setLevel(level)
    formatter = RequestFormatter(FORMAT, DATEFMT)

    file_handler = RotatingFileHandler(f"logs/{file}", maxBytes=10**6, backupCount=3)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    if to_stdout:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

    return logger

request_logger = setup_logger("request-logger", "requests.log", level=logging.INFO, to_stdout=True)
stack_logger = setup_logger("stack-logger", "stack.log", level=logging.DEBUG)
independent_logger = setup_logger("independent-logger", "independent.log", level=logging.DEBUG)

@app.before_request
def log_request_start():
    global request_counter
    g.start_time = time.time()
    g.request_number = request_counter
    request_logger.info(
        "Incoming request | #%s | resource: %s | HTTP Verb %s",
        request_counter,
        request.path,
        request.method,
        extra={"_request_number": request_counter}
    )

@app.after_request
def log_request_end(response):
    global request_counter
    duration_ms = int((time.time() - g.start_time) * 1000)
    request_logger.debug(
        "request duration: %sms",
        duration_ms,
        extra={"_request_number": g.request_number}
    )
    request_counter += 1
    return response

@app.route('/calculator/health', methods=['GET'])
def health():
    return Response("OK", status=200, mimetype='text/plain')

@app.route('/calculator/stack/size', methods=['GET'])
def get_stack_size():
    size = len(stack)
    elements = list(reversed(stack))  # first == top
    stack_logger.info("Stack size is %d", size, extra={"_request_number": g.request_number})
    if size > 0:
        stack_logger.debug("Stack content (first == top): [%s]", ','.join(map(str, elements)),
                           extra={"_request_number": g.request_number})
    return jsonify({"result": size}), 200

def required_argument_count(operation: str) -> int:
    return {
        "plus": 2, "minus": 2, "times": 2, "divide": 2,
        "pow": 2, "abs": 1, "fact": 1
    }.get(operation.lower(), -1)

def perform_operation(operation: str, args):
    op = operation.lower()
    if op == "plus":
        return args[0] + args[1]
    elif op == "minus":
        return args[0] - args[1]
    elif op == "times":
        return args[0] * args[1]
    elif op == "divide":
        if args[1] == 0:
            return "Error while performing operation Divide: division by 0"
        return args[0] // args[1]
    elif op == "pow":
        return args[0] ** args[1]
    elif op == "abs":
        return abs(args[0])
    elif op == "fact":
        if args[0] < 0:
            return "Error while performing operation Factorial: not supported for the negative number"
        return factorial(args[0])
    else:
        return f"Error: unknown operation: {operation}"

@app.route('/calculator/independent/calculate', methods=['POST'])
def independent_calculate():
    data = request.get_json()
    if not data or 'arguments' not in data or 'operation' not in data:
        msg = "Missing arguments or operation"
        independent_logger.error("Server encountered an error ! message: %s", msg, extra={"_request_number": g.request_number})
        return jsonify({"errorMessage": msg}), 409

    args = data['arguments']
    op_input = data['operation']
    op = op_input.lower()
    required = required_argument_count(op)

    if required == -1:
        msg = f"Error: unknown operation: {op_input}"
        independent_logger.error("Server encountered an error ! message: %s", msg, extra={"_request_number": g.request_number})
        return jsonify({"errorMessage": msg}), 409
    if len(args) < required:
        msg = f"Error: Not enough arguments to perform the operation {op_input}"
        independent_logger.error("Server encountered an error ! message: %s", msg, extra={"_request_number": g.request_number})
        return jsonify({"errorMessage": msg}), 409
    if len(args) > required:
        msg = f"Error: Too many arguments to perform the operation {op_input}"
        independent_logger.error("Server encountered an error ! message: %s", msg, extra={"_request_number": g.request_number})
        return jsonify({"errorMessage": msg}), 409

    result = perform_operation(op_input, args)
    if isinstance(result, str) and result.startswith("Error"):
        independent_logger.error("Server encountered an error ! message: %s", result, extra={"_request_number": g.request_number})
        return jsonify({"errorMessage": result}), 409

    independent_logger.info(
        "Performing operation %s. Result is %s",
        op_input, result,
        extra={"_request_number": g.request_number}
    )
    independent_logger.debug(
        "Performing operation: %s(%s) = %s",
        op_input,
        ','.join(map(str, args)),
        result,
        extra={"_request_number": g.request_number}
    )

    actions.append({
        "flavor": "INDEPENDENT",
        "operation": op_input,
        "arguments": args,
        "result": result
    })
    return jsonify({"result": result}), 200

@app.route('/calculator/stack/arguments', methods=['PUT'])
def add_arguments():
    data = request.get_json()
    if not data or 'arguments' not in data or not isinstance(data['arguments'], list):
        return jsonify({"errorMessage": "Missing or invalid 'arguments' list"}), 409

    for value in data['arguments']:
        if not isinstance(value, int):
            return jsonify({"errorMessage": "All arguments must be integers"}), 409

    before = len(stack)
    args = data['arguments']
    for value in args:
        stack.append(value)
    after = len(stack)

    stack_logger.info(
        "Adding total of %d argument(s) to the stack | Stack size: %d",
        len(args), after,
        extra={"_request_number": g.request_number}
    )
    stack_logger.debug(
        "Adding arguments: %s | Stack size before %d | stack size after %d",
        ','.join(map(str, args)), before, after,
        extra={"_request_number": g.request_number}
    )

    return jsonify({"result": after}), 200

@app.route('/calculator/stack/operate', methods=['GET'])
def stack_operate():
    op_input = request.args.get("operation", "")
    op = op_input.lower()
    required = required_argument_count(op)

    if required == -1:
        msg = f"Error: unknown operation: {op_input}"
        stack_logger.error("Server encountered an error ! message: %s", msg, extra={"_request_number": g.request_number})
        return jsonify({"errorMessage": msg}), 409

    if len(stack) < required:
        msg = f"Error: cannot implement operation {op_input}. It requires {required} arguments and the stack has only {len(stack)} arguments"
        stack_logger.error("Server encountered an error ! message: %s", msg, extra={"_request_number": g.request_number})
        return jsonify({"errorMessage": msg}), 409

    args = [stack.pop() for _ in range(required)]
    result = perform_operation(op_input, args)

    if isinstance(result, str) and result.startswith("Error"):
        stack.extend(reversed(args))
        stack_logger.debug(
            "Performing operation: %s(%s) = %s",
            op_input,
            ','.join(map(str, args)),
            result,
            extra={"_request_number": g.request_number}
        )
        stack_logger.error("Server encountered an error ! message: %s", result, extra={"_request_number": g.request_number})
        return jsonify({"errorMessage": result}), 409

    after = len(stack)
    stack_logger.info(
        "Performing operation %s. Result is %s | stack size: %d",
        op_input, result, after,
        extra={"_request_number": g.request_number}
    )
    stack_logger.debug(
        "Performing operation: %s(%s) = %s",
        op_input,
        ','.join(map(str, args)),
        result,
        extra={"_request_number": g.request_number}
    )

    # 👇 לוודא שזה קיים תמיד
    actions.append({
        "flavor": "STACK",
        "operation": op_input,
        "arguments": args,
        "result": result
    })

    return jsonify({"result": result}), 200

@app.route('/calculator/stack/arguments', methods=['DELETE'])
def remove_arguments_from_stack():
    count_str = request.args.get("count")
    if count_str is None or not count_str.isdigit():
        return jsonify({"errorMessage": "Missing or invalid 'count' parameter"}), 409

    count = int(count_str)
    if len(stack) < count:
        return jsonify({
            "errorMessage": f"Error: cannot remove {count} from the stack. It has only {len(stack)} arguments"
        }), 409

    for _ in range(count):
        stack.pop()

    after = len(stack)
    stack_logger.info(
        "Removing total %d argument(s) from the stack | Stack size: %d",
        count, after,
        extra={"_request_number": g.request_number}
    )

    return jsonify({"result": after}), 200

@app.route('/calculator/history', methods=['GET'])
def get_history():
    flavor = request.args.get("flavor")

    if flavor:
        if flavor not in ["STACK", "INDEPENDENT"]:
            return jsonify({"errorMessage": "Invalid flavor parameter"}), 409
        filtered = [action for action in actions if action["flavor"] == flavor]

        # 👇 זה מה שחסר לך! אם יש flavor = STACK, כן צריך לכתוב לוג ל־stack
        if flavor == "STACK":
            stack_logger.info(
                "History: So far total %d stack actions",
                len(filtered),
                extra={"_request_number": g.request_number}
            )
        elif flavor == "INDEPENDENT":
            independent_logger.info(
                "History: So far total %d independent actions",
                len(filtered),
                extra={"_request_number": g.request_number}
            )

    else:
        filtered_stack = [a for a in actions if a["flavor"] == "STACK"]
        filtered_indep = [a for a in actions if a["flavor"] == "INDEPENDENT"]
        filtered = filtered_stack + filtered_indep

        # 👇 גם כאן חשוב להדפיס תמיד
        stack_logger.info(
            "History: So far total %d stack actions",
            len(filtered_stack),
            extra={"_request_number": g.request_number}
        )
        independent_logger.info(
            "History: So far total %d independent actions",
            len(filtered_indep),
            extra={"_request_number": g.request_number}
        )

    return jsonify({"result": filtered}), 200

@app.route('/logs/level', methods=['GET'])
def get_logger_level():
    logger_name = request.args.get("logger-name")
    if not logger_name:
        return "Missing logger-name parameter", 400

    logger = logging.getLogger(logger_name)
    if not logger.handlers:
        return f"Logger '{logger_name}' not found", 404

    level_name = logging.getLevelName(logger.getEffectiveLevel())
    return level_name.upper(), 200

@app.route('/logs/level', methods=['PUT'])
def set_logger_level():
    logger_name = request.args.get("logger-name")
    level_str = request.args.get("logger-level")

    if not logger_name or not level_str:
        return "Missing logger-name or logger-level parameter", 400

    level_str = level_str.upper()
    if level_str not in ["ERROR", "INFO", "DEBUG"]:
        return "Invalid level. Must be ERROR, INFO or DEBUG", 400

    logger = logging.getLogger(logger_name)
    if not logger.handlers:
        return f"Logger '{logger_name}' not found", 404

    logger.setLevel(getattr(logging, level_str))
    return level_str, 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8496)



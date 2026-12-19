from ide.backend_server.app import app
import json

def test_lang(lang):
    with app.test_client() as client:
        payload = {
            "bblText": "SET x TO 7\nSET y TO 5\nPRINT \"sum=\" + (x + y)",
            "lang": lang
        }
        response = client.post("/run_interpreter", 
                               data=json.dumps(payload), 
                               content_type="application/json")
        data = response.get_json()
        status = data.get("status")
        output = data.get("executionOutput", "")
        hint_found = "Hint: Native compiler invocation" in output
        print(f"Lang: {lang}, Status: {status}, Hint Found: {hint_found}")

test_lang("c")
test_lang("cpp")

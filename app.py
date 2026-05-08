from flask import Flask, render_template, request, jsonify
import requests
import time

app = Flask(__name__)

def decode_abstract(inv_index):
    if not inv_index:
        return "No abstract available"

    words = []
    for word, positions in inv_index.items():
        for pos in positions:
            words.append((pos, word))

    words = sorted(words)
    return " ".join([w for _, w in words])


def get_field(title):
    title = (title or "").lower()

    if "medical" in title or "health" in title or "disease" in title:
        return "Healthcare"
    elif "finance" in title or "financial" in title:
        return "Finance"
    elif "language" in title or "nlp" in title or "text" in title:
        return "NLP"
    else:
        return "Computer Science"


def empty_response(status, start_time):
    return {
        "nodes": [],
        "edges": [],
        "metrics": {
            "total_nodes": 0,
            "total_edges": 0,
            "time": round(time.time() - start_time, 2),
            "status": status
        }
    }


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/search", methods=["POST"])
def search():
    start_time = time.time()

    try:
        query = request.json.get("query", "").strip()

        if not query:
            return jsonify(empty_response("Empty Input", start_time))

        response = requests.get(
    "https://api.openalex.org/works",
    params={
        "search": query,
        "per_page": 5,
        "mailto": "yourmail@example.com"
    },
    headers={
        "User-Agent": "CitationGraphProject/1.0 (mailto:yourmail@example.com)"
    },
    timeout=30
)

        if response.status_code != 200:
            print("OpenAlex Search Error:", response.status_code, response.text[:200])
            return jsonify(empty_response("API Error", start_time))

        data = response.json()

    except Exception as e:
        print("Search Error:", e)
        return jsonify(empty_response("Fetch Error", start_time))

    nodes = []
    edges = []
    seen_ids = set()

    nodes.append({
        "id": "MAIN",
        "title": "Seed Concept",
        "label": query[:30] + "...",
        "year": "",
        "authors": [],
        "abstract": query,
        "link": "",
        "field": "Input"
    })

    for paper in data.get("results", []):
        pid = paper.get("id")

        if not pid or pid in seen_ids:
            continue

        seen_ids.add(pid)

        title = paper.get("title") or "No Title"
        year = paper.get("publication_year", "")
        abstract = decode_abstract(paper.get("abstract_inverted_index"))
        authors = [
            a.get("author", {}).get("display_name", "Unknown Author")
            for a in paper.get("authorships", [])
        ]

        nodes.append({
            "id": pid,
            "title": title,
            "label": title[:40],
            "year": year,
            "authors": authors,
            "abstract": abstract,
            "link": pid,
            "field": get_field(title)
        })

        edges.append({
            "source": "MAIN",
            "target": pid
        })

    metrics = {
        "total_nodes": len(nodes),
        "total_edges": len(edges),
        "time": round(time.time() - start_time, 2),
        "status": "Good"
    }

    print("Search Time:", metrics["time"])

    return jsonify({
        "nodes": nodes,
        "edges": edges,
        "metrics": metrics
    })


@app.route("/expand", methods=["POST"])
def expand():
    start_time = time.time()

    try:
        paper_id = request.json.get("id", "")

        if not paper_id or paper_id == "MAIN":
            return jsonify(empty_response("No Expansion for Main Node", start_time))

        response = requests.get(paper_id, timeout=20)

        if response.status_code != 200:
            print("OpenAlex Expand Error:", response.status_code, response.text[:200])
            return jsonify(empty_response("API Error", start_time))

        data = response.json()

    except Exception as e:
        print("Expand Error:", e)
        return jsonify(empty_response("Fetch Error", start_time))

    nodes = []
    edges = []
    seen_ids = set()

    for ref in data.get("referenced_works", [])[:5]:
        if ref in seen_ids:
            continue

        seen_ids.add(ref)

        try:
            ref_response = requests.get(ref, timeout=20)

            if ref_response.status_code != 200:
                continue

            ref_data = ref_response.json()

        except Exception as e:
            print("Reference Fetch Error:", e)
            continue

        title = ref_data.get("title") or "No Title"
        year = ref_data.get("publication_year", "")
        abstract = decode_abstract(ref_data.get("abstract_inverted_index"))
        authors = [
            a.get("author", {}).get("display_name", "Unknown Author")
            for a in ref_data.get("authorships", [])
        ]

        nodes.append({
            "id": ref,
            "title": title,
            "label": title[:40],
            "year": year,
            "authors": authors,
            "abstract": abstract,
            "link": ref,
            "field": get_field(title)
        })

        edges.append({
            "source": paper_id,
            "target": ref
        })

    metrics = {
        "total_nodes": len(nodes),
        "total_edges": len(edges),
        "time": round(time.time() - start_time, 2),
        "status": "Stable"
    }

    print("Expand Time:", metrics["time"])

    return jsonify({
        "nodes": nodes,
        "edges": edges,
        "metrics": metrics
    })


if __name__ == "__main__":
    app.run(debug=True)
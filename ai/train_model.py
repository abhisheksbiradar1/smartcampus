import csv
import json
import os
from collections import Counter
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

AI_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(AI_DIR, "complaints_data.csv")
CATEGORY_MODEL_PATH = os.path.join(AI_DIR, "category_model.pkl")
PRIORITY_MODEL_PATH = os.path.join(AI_DIR, "priority_model.pkl")
METRICS_PATH = os.path.join(AI_DIR, "metrics.json")

# Balanced labelled dataset: (text, category, priority)
SAMPLE_DATA = [
    # Electrical (16)
    ("Sparking power socket in physics lab burning smell", "Electrical", "Critical"),
    ("Live exposed wire hanging near classroom door", "Electrical", "Critical"),
    ("Smoke coming from electrical switchboard in corridor", "Electrical", "Critical"),
    ("Student got mild electric shock from wall plug", "Electrical", "Critical"),
    ("Complete power outage in Block A third floor during exam", "Electrical", "High"),
    ("Circuit breaker keeps tripping whenever AC starts", "Electrical", "High"),
    ("Ceiling fan stopped working and making loud noise", "Electrical", "Medium"),
    ("Two tube lights flickering in Room 204", "Electrical", "Medium"),
    ("Power socket near bench 3 has no electricity", "Electrical", "Medium"),
    ("Classroom exhaust fan not rotating properly", "Electrical", "Medium"),
    ("Switch plate cracked and loose on the wall", "Electrical", "Medium"),
    ("Street light outside library entrance is off at night", "Electrical", "High"),
    ("Emergency exit sign light not glowing", "Electrical", "High"),
    ("One bulb fused in staircase landing", "Electrical", "Low"),
    ("Wall clock stopped working needs battery change", "Electrical", "Low"),
    ("Fan regulator knob stuck on speed 3", "Electrical", "Low"),

    # Internet/Wi-Fi (16)
    ("Wi-Fi completely down in CSE seminar hall during presentation", "Internet/Wi-Fi", "High"),
    ("Campus Wi-Fi router blinking red no internet access", "Internet/Wi-Fi", "High"),
    ("Entire library has no internet connection for online exam", "Internet/Wi-Fi", "Critical"),
    ("LAN port dead on systems 1 to 10 in computer lab", "Internet/Wi-Fi", "High"),
    ("Cannot login to campus Wi-Fi captive portal error", "Internet/Wi-Fi", "High"),
    ("Ethernet cable damaged near projector desk", "Internet/Wi-Fi", "Medium"),
    ("Wi-Fi keeps disconnecting every five minutes in Block B", "Internet/Wi-Fi", "Medium"),
    ("Very slow internet speed in reading room", "Internet/Wi-Fi", "Medium"),
    ("Projector HDMI cable not connecting to laptop", "Internet/Wi-Fi", "Medium"),
    ("Weak Wi-Fi signal inside Room 305 corner seats", "Internet/Wi-Fi", "Low"),
    ("Printer on network not responding to print jobs", "Internet/Wi-Fi", "Medium"),
    ("Wi-Fi password page takes too long to load", "Internet/Wi-Fi", "Low"),
    ("Router power adapter unplugged or loose on ceiling", "Internet/Wi-Fi", "Medium"),
    ("Network switch making buzzing sound in server rack", "Internet/Wi-Fi", "High"),
    ("Smart board software stuck not updating over wifi", "Internet/Wi-Fi", "Medium"),
    ("Need better Wi-Fi coverage in courtyard seating", "Internet/Wi-Fi", "Low"),

    # Classroom (16)
    ("Broken glass window pane sharp edges in Room 101", "Classroom", "Critical"),
    ("Classroom ceiling plaster flaking and falling on desks", "Classroom", "Critical"),
    ("Main classroom door lock jammed students stuck", "Classroom", "High"),
    ("Broken bench leg in Room 204 front row", "Classroom", "Medium"),
    ("Whiteboard marker tray came loose from wall", "Classroom", "Low"),
    ("Wooden desk top cracked and wobbling", "Classroom", "Medium"),
    ("Window latch broken cannot close during rain", "Classroom", "High"),
    ("Door hinge squeaking and not shutting properly", "Classroom", "Low"),
    ("Podium stand wobbly near teacher desk", "Classroom", "Low"),
    ("Curtain rod fell down near back window", "Classroom", "Medium"),
    ("Blackboard surface faded hard to read notes", "Classroom", "Low"),
    ("Missing chairs in seminar room only 40 seats", "Classroom", "Medium"),
    ("Bench screw sticking out tearing clothes", "Classroom", "High"),
    ("Minor paint peeling near back wall corner", "Classroom", "Low"),
    ("Door stopper rubber missing on Room 210", "Classroom", "Low"),
    ("Projector screen stuck halfway and will not pull down", "Classroom", "Medium"),

    # Laboratory (16)
    ("Chemical fume hood exhaust failed strong gas smell", "Laboratory", "Critical"),
    ("Fire extinguisher missing from chemistry lab entrance", "Laboratory", "Critical"),
    ("AC leaking water directly onto computer lab CPUs", "Laboratory", "Critical"),
    ("Oscilloscope stopped turning on in electronics lab", "Laboratory", "High"),
    ("Lab desktop PC showing blue screen crash", "Laboratory", "Medium"),
    ("Microscope lens scratched and blurry in bio lab", "Laboratory", "Medium"),
    ("Broken keyboard and mouse on terminal 14", "Laboratory", "Low"),
    ("Soldering iron stand missing in hardware lab", "Laboratory", "Medium"),
    ("Gas burner valve leaking in chemistry lab", "Laboratory", "Critical"),
    ("UPS battery beeping continuously in server lab", "Laboratory", "High"),
    ("Lab stool height adjustment lever broken", "Laboratory", "Low"),
    ("Centrifuge machine vibrating unusually loudly", "Laboratory", "High"),
    ("Software license expired on CAD lab computers", "Laboratory", "High"),
    ("Monitor display flickering green on PC number 7", "Laboratory", "Medium"),
    ("Protective safety goggles rack empty in lab", "Laboratory", "High"),
    ("Loose rubber foot on digital weighing scale", "Laboratory", "Low"),

    # Water supply (16)
    ("Main drinking water pipe burst flooding corridor", "Water supply", "Critical"),
    ("No drinking water in Block A and B since morning", "Water supply", "High"),
    ("Water cooler leaking continuously making floor slippery", "Water supply", "High"),
    ("Overhead water tank overflowing continuously", "Water supply", "High"),
    ("Tap handle broken water gushing out in hallway", "Water supply", "High"),
    ("Muddy dirty drinking water coming from cooler", "Water supply", "Critical"),
    ("Water cooler not cooling water warm all day", "Water supply", "Medium"),
    ("Slow dripping tap near staircase ground floor", "Water supply", "Low"),
    ("Water purifier filter change alert blinking red", "Water supply", "Medium"),
    ("Low water pressure in second floor water dispenser", "Water supply", "Medium"),
    ("Drain pipe under sink leaking into cabinet", "Water supply", "Medium"),
    ("Cooler cup tray clogged with stagnant water", "Water supply", "Medium"),
    ("One push button tap jammed at drinking station", "Water supply", "Medium"),
    ("Water cooler making mild rattling sound", "Water supply", "Low"),
    ("Tiny moisture dampness on wall near water line", "Water supply", "Low"),
    ("RO dispenser button loose but still works", "Water supply", "Low"),

    # Washroom (16)
    ("Sewage drain overflowing in ground floor washroom", "Washroom", "Critical"),
    ("No water supply inside ladies washroom second floor", "Washroom", "High"),
    ("Blocked toilet overflowing bad smell spreading", "Washroom", "Critical"),
    ("Flush tank broken and not refilling in stall 2", "Washroom", "High"),
    ("Washroom door latch broken cannot lock inside", "Washroom", "High"),
    ("Hand soap dispenser empty in gents washroom", "Washroom", "Medium"),
    ("Washbasin pipe leaking water onto washroom tiles", "Washroom", "Medium"),
    ("Bad foul smell in boys washroom needs deep clean", "Washroom", "High"),
    ("Mirror cracked on wall above sink", "Washroom", "Medium"),
    ("Hand dryer not blowing hot air", "Washroom", "Low"),
    ("Health faucet hose leaking drops", "Washroom", "Medium"),
    ("Exhaust fan not working inside washroom", "Washroom", "Medium"),
    ("Tissue paper holder empty near basin", "Washroom", "Low"),
    ("Sink stopper missing in washbasin 1", "Washroom", "Low"),
    ("Broken floor tile near washroom doorway", "Washroom", "Medium"),
    ("Loose coat hook on washroom door", "Washroom", "Low"),

    # Cleaning (16)
    ("Spilled oil on staircase steps people slipping", "Cleaning", "Critical"),
    ("Garbage bin overflowing attracting flies near canteen", "Cleaning", "High"),
    ("Classroom floor very dusty not swept for two days", "Cleaning", "Medium"),
    ("Broken glass bottle pieces scattered near parking", "Cleaning", "High"),
    ("Dead bird or pest smell in Block C back corridor", "Cleaning", "High"),
    ("Cobwebs hanging near ceiling fan and corners", "Cleaning", "Low"),
    ("Empty plastic bottles piled up behind auditorium", "Cleaning", "Medium"),
    ("Coffee spilled on desk in Room 302 sticky", "Cleaning", "Medium"),
    ("Dustbin liner missing inside classroom bin", "Cleaning", "Low"),
    ("Mud footprints across main entrance hallway", "Cleaning", "Medium"),
    ("Need extra dustbin near seminar hall door", "Cleaning", "Low"),
    ("Chalk dust buildup on board ledge", "Cleaning", "Low"),
    ("Dry leaves blocking outdoor courtyard drain", "Cleaning", "Medium"),
    ("Spider webs on notice board glass frame", "Cleaning", "Low"),
    ("Stain on library reading table needs wiping", "Cleaning", "Low"),
    ("Trash piled outside hostel gate overnight", "Cleaning", "High"),

    # Other (16)
    ("Stray dog chased student near main gate", "Other", "High"),
    ("Parking lot gate jammed cars blocked inside", "Other", "High"),
    ("ID card printing machine broken at admin desk", "Other", "Medium"),
    ("Campus canteen food quality complaint stale snacks", "Other", "High"),
    ("Lost and found locker key missing", "Other", "Low"),
    ("Cycle stand shade net torn by wind", "Other", "Medium"),
    ("Library book barcode scanner needs recalibration", "Other", "Medium"),
    ("Notice board glass door squeaks when opened", "Other", "Low"),
    ("Suggestion box lock broken near office", "Other", "Low"),
    ("Direction signboard faded near Block B junction", "Other", "Low"),
    ("Shuttle bus arrived 25 minutes late today", "Other", "Medium"),
    ("Sports room badminton net torn", "Other", "Low"),
    ("Gym treadmill emergency cord missing", "Other", "High"),
    ("Outdoor bench paint worn out in garden", "Other", "Low"),
    ("Security guard booth intercom static noise", "Other", "Medium"),
    ("Broken railing weld on ramp near entrance", "Other", "Critical"),
]


def save_csv():
    with open(DATA_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "category", "priority"])
        writer.writerows(SAMPLE_DATA)


def train_pipeline(X, y, label_name):
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )
    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")),
        ("clf", LogisticRegression(max_iter=1000, C=3.0)),
    ])
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_test)
    acc = round(accuracy_score(y_test, preds) * 100, 1)
    f1 = round(f1_score(y_test, preds, average="weighted") * 100, 1)

    print(f"\n===== {label_name} MODEL =====")
    print(f"Train samples: {len(X_train)} | Test samples: {len(X_test)}")
    print(f"Accuracy: {acc}% | Weighted F1: {f1}%")
    print(classification_report(y_test, preds, zero_division=0))

    # Refit on full dataset before saving for best live predictions
    pipe.fit(X, y)
    return pipe, {"accuracy": acc, "weighted_f1": f1, "test_size": len(X_test)}


if __name__ == "__main__":
    save_csv()
    df = pd.read_csv(DATA_PATH)
    print(f"Saved {len(df)} labelled complaints to {DATA_PATH}")
    print("Categories:", dict(Counter(df["category"])))
    print("Priorities:", dict(Counter(df["priority"])))

    cat_model, cat_metrics = train_pipeline(df["text"], df["category"], "CATEGORY")
    pri_model, pri_metrics = train_pipeline(df["text"], df["priority"], "PRIORITY")

    joblib.dump(cat_model, CATEGORY_MODEL_PATH)
    joblib.dump(pri_model, PRIORITY_MODEL_PATH)

    metrics = {
        "total_samples": len(df),
        "category": cat_metrics,
        "priority": pri_metrics,
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(f"\nModels saved in {AI_DIR}!")
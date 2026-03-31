import pandas as pd
import numpy as np
import time
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix
)
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, StackingClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.svm import SVC
from sklearn.linear_model import LogisticRegression
import joblib
import seaborn as sns
import matplotlib.pyplot as plt

# Load data
df = pd.read_csv("TARP.csv")

# Features and target
features = [
    'Soil Moisture', 'Temperature', 'Soil Humidity', 'Time',
    'Air temperature (C)', 'Wind speed (Km/h)', 'Air humidity (%)',
    'Wind gust (Km/h)', 'Pressure (KPa)'
]
target = 'Status'

df = df[features + [target]].dropna()

# Encode target
le = LabelEncoder()
df[target] = le.fit_transform(df[target])
joblib.dump(le, "label_encoder.pkl")

X = df[features]
y = df[target]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

# Define models
models = {
    "DecisionTree": DecisionTreeClassifier(),
    "RandomForest": RandomForestClassifier(n_estimators=100, random_state=42),
    "SVM": SVC(probability=True),
    "NaiveBayes": GaussianNB(),
    "XGBoost": GradientBoostingClassifier(),
    "Stacking": StackingClassifier(
        estimators=[
            ('rf', RandomForestClassifier()),
            ('svc', SVC(probability=True)),
            ('nb', GaussianNB())
        ],
        final_estimator=LogisticRegression()
    )
}

results = []
best_model = None
best_score = 0
best_model_name = ""

for name, model in models.items():
    print(f"\n----- {name} -----")
    
    # Train
    model.fit(X_train, y_train)
    
    # Inference Time
    start_time = time.time()
    y_pred = model.predict(X_test)
    infer_time = time.time() - start_time
    
    # Metrics
    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred, average="weighted", zero_division=0)
    rec = recall_score(y_test, y_pred, average="weighted", zero_division=0)
    f1 = f1_score(y_test, y_pred, average="weighted", zero_division=0)

    # Specificity = TN / (TN + FP) — only meaningful for binary, here we average if multiclass
    cm = confusion_matrix(y_test, y_pred)
    if cm.shape[0] == 2:  # binary
        tn, fp, fn, tp = cm.ravel()
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0
    else:  # multiclass -> macro specificity
        spec = np.mean([
            cm[i, i] / (cm[i, :].sum()) if cm[i, :].sum() > 0 else 0
            for i in range(cm.shape[0])
        ])
    
    # AUC-ROC
    try:
        if len(np.unique(y)) == 2:  # binary
            y_prob = model.predict_proba(X_test)[:, 1]
            auc = roc_auc_score(y_test, y_prob)
        else:  # multiclass
            y_prob = model.predict_proba(X_test)
            auc = roc_auc_score(y_test, y_prob, multi_class="ovr")
    except:
        auc = 0  # some models might not support predict_proba
    
    # Print report
    print(f"Accuracy: {acc:.4f}")
    print(f"Precision: {prec:.4f}")
    print(f"Recall: {rec:.4f}")
    print(f"F1 Score: {f1:.4f}")
    print(f"Specificity: {spec:.4f}")
    print(f"AUC-ROC: {auc:.4f}")
    print(f"Inference Time: {infer_time*1000:.2f} ms")

    # Store results
    results.append({
        "Model": name,
        "Accuracy": acc,
        "Precision": prec,
        "Recall": rec,
        "F1 Score": f1,
        "Specificity": spec,
        "AUC-ROC": auc,
        "Inference Time (ms)": infer_time * 1000
    })
    
    # Track best model
    if acc > best_score:
        best_score = acc
        best_model = model
        best_model_name = name

print(f"\nBest model: {best_model_name} with accuracy {best_score:.4f}")

# Save best model
joblib.dump(best_model, "best_model.pkl")

# Results DataFrame
results_df = pd.DataFrame(results)
print("\nModel Comparison:\n", results_df)

# Plot bar charts for each metric
metrics = ["Accuracy", "Precision", "Recall", "F1 Score", "Specificity", "AUC-ROC", "Inference Time (ms)"]

for metric in metrics:
    plt.figure(figsize=(7, 4))
    sns.barplot(x="Model", y=metric, data=results_df)
    plt.title(f"Model Comparison - {metric}")
    plt.ylabel(metric)
    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.show()

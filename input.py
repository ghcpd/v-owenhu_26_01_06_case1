import yaml
import requests
import openpyxl
import joblib

def load_config(path):
    with open(path, "r") as f:
        return yaml.safe_load(f)

def fetch_remote_data(url):
    return requests.get(url).text

def read_excel(path):
    book = openpyxl.load_workbook(path)
    sheet = book.active
    return [cell.value for cell in sheet[1]]

def load_model(path):
    return joblib.load(path)

def main():
    cfg = load_config("config.yaml")
    data = fetch_remote_data(cfg["data_url"])
    header = read_excel(cfg["excel_path"])
    model = load_model(cfg["model_path"])
    print("Loaded", header, model)

if __name__ == "__main__":
    main()

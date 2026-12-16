import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from scripts import analyze
from tests.test_analysis import fixture


def backup():
    data = json.loads(Path("public/data/news.json").read_text())
    item, response = fixture()
    link = data["items"][0]["link"]
    item["link"] = response["facts"][0]["link"] = link
    mock = Mock(side_effect=['{"label":"PASS"}',json.dumps(response)])
    settings = dict(enabled=True,allow_paid=True,budget_microusd=2,reserve_per_request_microusd=1,
                    model="mock",min_chars=100,prompt_version="test-v1")
    with TemporaryDirectory() as tmp:
        result = analyze.process(item,settings,Path(tmp),mock)
    return dict(version=3,articles=[],notes=[],reading={},topics=[],
                opportunities=[dict(link=link,ai=result["ai"],history=[])])


if __name__ == "__main__":
    print(json.dumps(backup()))

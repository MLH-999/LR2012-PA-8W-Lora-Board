from pathlib import Path
from datetime import datetime
import json
import time
import requests

root = Path(__file__).resolve().parents[1]
components = json.loads((root / 'eda-work' / 'case5_mainboard_components.json').read_text(encoding='utf-8'))
candidates = json.loads((root / 'eda-work' / 'case5_passive_candidates.json').read_text(encoding='utf-8'))
codes = sorted({r['lcsc'] for r in components if r.get('lcsc')} | set(candidates.values()))
session = requests.Session()
session.headers.update({
    'User-Agent': 'Mozilla/5.0',
    'Referer': 'https://www.lcsc.com/',
    'Cookie': 'currencyCode=CNY',
})
results = {}
api = 'https://wmsc.lcsc.com/ftps/wm/product/detail'
for index, code in enumerate(codes, 1):
    item = {
        'lcsc': code,
        'fetched_at': datetime.now().astimezone().isoformat(timespec='seconds'),
        'source_name': 'LCSC Electronics',
        'source_url': f'https://www.lcsc.com/product-detail/{code}.html',
        'api_url': f'{api}?productCode={code}&currency=CNY',
    }
    for attempt in range(2):
        try:
            response = session.get(api, params={'productCode': code, 'currency': 'CNY'}, timeout=30)
            item['http_status'] = response.status_code
            payload = response.json()
            item['api_code'] = payload.get('code')
            result = payload.get('result')
            if response.status_code == 200 and payload.get('code') == 200 and result:
                keep = [
                    'productCode', 'productModel', 'productNameEn', 'brandNameEn', 'encapStandard',
                    'stockNumber', 'stockSz', 'minBuyNumber', 'maxBuyNumber', 'minPacketNumber',
                    'split', 'productUnit', 'minPacketUnit', 'isPreSale', 'isReel', 'isHot',
                    'productPriceList', 'productDescEn', 'productIntroEn', 'pdfUrl', 'paramVOList',
                    'domesticStockVO', 'overseasStockVO', 'authenticationList', 'currencyType',
                    'productCycle', 'reelPrice',
                ]
                item.update({key: result.get(key) for key in keep})
                item['status'] = 'ok'
                break
            item['status'] = 'not_found'
            item['message'] = payload.get('msg')
            break
        except Exception as exc:
            item['status'] = 'error'
            item['message'] = str(exc)
            if attempt == 0:
                time.sleep(2)
    results[code] = item
    print(f'[{index}/{len(codes)}] {code}: {item["status"]}, stock={item.get("stockNumber")}, model={item.get("productModel")}', flush=True)
    time.sleep(0.25)

out = root / 'eda-work' / 'case5_mainboard_lcsc_supply.json'
out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
print('Saved:', out)
print('OK:', sum(v['status'] == 'ok' for v in results.values()), 'Total:', len(results))
print('Non-OK:', [(k, v['status'], v.get('message')) for k, v in results.items() if v['status'] != 'ok'])

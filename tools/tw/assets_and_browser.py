#!/usr/bin/env python3
"""圖片唯讀盤點、既有模板重製，以及臺灣導航與原作來源頁的瀏覽器驗證。"""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import unquote
from urllib.request import urlopen
from traditionalize import ROOT, IMAGE_SUFFIXES, current_files, read, dump, cc
from browser_heading_contract import assert_reader_headings_match_runtime


def audit_assets(rendered: bool) -> None:
    files=current_files();pictures=[]
    for path in files:
        if Path(path).suffix.lower() not in IMAGE_SUFFIXES:continue
        raw=(ROOT/path).read_bytes();item={'path':path,'sha256':hashlib.sha256(raw).hexdigest(),'status':'needs_review'}
        if path=='og.png':
            assert raw[:8]==b'\x89PNG\r\n\x1a\n','封面不是PNG'
            width,height=struct.unpack('>II',raw[16:24]);assert (width,height)==(1200,630)
            item.update({'width':width,'height':height,'contains_text':True,'locale':'zh-TW','source_template':'tools/og.html','status':'regenerated_from_traditional_template' if rendered else 'existing_traditional_asset'})
        elif path.endswith('.svg'):
            item.update({'contains_text':bool(re.search(r'<(?:text|tspan)\b',raw.decode())),'status':'vector_source_checked'})
        else:raise RuntimeError('發現未分類圖片，不能宣稱全部完成：'+path)
        pictures.append(item)
    badges=[];inline=[]
    for path in files:
        if not path.endswith(('.md','.html')):continue
        text=read(path)
        for match in re.finditer(r'https://img\.shields\.io/badge/[^\s<>"\)]+',text):
            value=match.group();decoded=unquote(value)
            assert cc().convert(decoded)==decoded,'徽章仍含待轉文字：'+path
            badges.append({'path':path,'url':value,'status':'encoded_text_traditionalized'})
        for match in re.finditer(r'<svg\b.*?</svg>',text,re.S):
            contains=bool(re.search(r'<(?:text|tspan)\b',match.group()))
            inline.append({'path':path,'contains_text':contains,'status':'text_checked' if contains else 'no_text_icon'})
    if not rendered:
        saved=json.loads(read('localization/assets-inventory.json'));old={p['path']:p for p in saved['raster_and_vector_files']}
        if len(old)!=len(pictures):raise RuntimeError('圖片數量與盤點不同')
        for item in pictures:
            prior=old.get(item['path'])
            if prior is None or any(prior.get(k)!=item.get(k) for k in ('sha256','width','height','contains_text')):raise RuntimeError('圖片已變更但盤點未更新：'+item['path'])
        if [(b['path'],b['url']) for b in saved['dynamic_badges']]!=[(b['path'],b['url']) for b in badges]:raise RuntimeError('徽章與盤點不同步')
        if [(v['path'],v['contains_text']) for v in saved['inline_svg']]!=[(v['path'],v['contains_text']) for v in inline]:raise RuntimeError('SVG與盤點不同步')
        print('PASS：圖片稽核一致，沒有覆寫盤點清單。');return
    # 僅明確重製時更新圖片雜湊；保留原先人工審閱狀態。
    saved=json.loads(read('localization/assets-inventory.json'))
    old={p['path']:p for p in saved['raster_and_vector_files']}
    for item in pictures:
        item.update({k:v for k,v in old.get(item['path'],{}).items() if k not in {'sha256','width','height','contains_text'}})
    saved.update({'raster_and_vector_files':pictures,'dynamic_badges':badges,'inline_svg':inline})
    dump('localization/assets-inventory.json',saved)


@contextlib.contextmanager
def server():
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    proc=subprocess.Popen([sys.executable,'-m','http.server',str(port),'--bind','127.0.0.1','--directory',str(ROOT)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url=f'http://127.0.0.1:{port}/'
    try:
        for _ in range(100):
            try:
                with urlopen(url,timeout=1) as response:
                    if response.status==200:break
            except OSError:time.sleep(.1)
        else:raise RuntimeError('測試伺服器未啟動')
        yield url
    finally:
        proc.terminate()
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()


def run(render: bool,browser_test: bool) -> None:
    from playwright.sync_api import sync_playwright
    review=Path(os.environ.get('TW_REVIEW_DIR','/tmp/howtolivebetter-tw-review'));review.mkdir(parents=True,exist_ok=True)
    result={'scope':'工程與介面驗證，不代表765條臺灣正文查核完成','checks':[],'errors':[]};errors=[]
    with sync_playwright() as pw,server() as url:
        browser=pw.chromium.launch(**({'executable_path':os.environ['TW_CHROMIUM']} if os.environ.get('TW_CHROMIUM') else {}))
        context=browser.new_context(viewport={'width':1440,'height':1000},locale='zh-TW')
        context.route('**/*',lambda route:route.continue_() if route.request.url.startswith((url,'file:','data:')) else route.abort())
        page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
        if render:
            page.set_viewport_size({'width':1200,'height':630});page.goto(url+'tools/og.html',wait_until='networkidle');page.evaluate('document.fonts.ready')
            cover_text=page.locator('body').inner_text();assert cc().convert(cover_text)==cover_text,'封面文字仍有待轉字內容'
            overflow=page.evaluate('''() => {
              const out=[];const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
              while(walker.nextNode()){const n=walker.currentNode;if(!n.textContent.trim()||/^(STYLE|SCRIPT)$/.test(n.parentElement.tagName))continue;
                const r=document.createRange();r.selectNodeContents(n);
                for(const b of r.getClientRects())if(b.left< -1||b.right>1201||b.top< -1||b.bottom>631)out.push(n.textContent.trim());
              }return out;
            }''');assert not overflow,overflow
            boxes=[page.locator(s).bounding_box() for s in ('h1','.in p','.chips')];assert all(boxes)
            for a,b in zip(boxes,boxes[1:]):assert a['y']+a['height']<=b['y']+1,'封面內容重疊'
            page.screenshot(path=str(ROOT/'og.png'),animations='disabled');page.screenshot(path=str(review/'og-zh-TW.png'),animations='disabled')
            result['checks'].append('封面1200×630已由模板重新產生，文字未超出或重疊；需同步重製紀錄。')
        audit_assets(rendered=render)
        if browser_test:
            runtime=json.loads(read('localization/tw-edition/runtime.json'))
            expected_ids={row['id'] for row in runtime['items']}
            chapter_two=[row for row in runtime['items'] if row['id'].startswith('TW-02-')]
            item=next(row for row in runtime['items'] if 'criminal' in row['source_ids'])
            title=runtime['reader_source_titles']['criminal']
            for path in ('index.html','selfcheck.html','dist/HowToLiveBetter-TW.html'):
                page.goto(url+path,wait_until='domcontentloaded')
                page.wait_for_function('window.TWRuntime?.ready === true',timeout=30000)
                assert_reader_headings_match_runtime(page, runtime['items'], path)
                rendered_ids=set(page.locator('[data-id]').evaluate_all('cards => cards.map(card => card.dataset.id)'))
                assert rendered_ids==expected_ids,(path,'臺灣閱讀入口未顯示完整已核對runtime目錄',sorted(expected_ids-rendered_ids),sorted(rendered_ids-expected_ids))
                for chapter_item in chapter_two:
                    page.locator('#q').fill(chapter_item['title'])
                    assert page.locator(f'[data-id="{chapter_item["id"]}"]').count()==1,(path,chapter_item['id'],'搜尋無法找到正式第2章文章')
                page.locator('#q').fill('')
                rendered_copy=page.locator('[data-id]').evaluate_all('''cards => ({
                  rawMarkdown: cards.some(card => card.innerText.includes('](')),
                  rawEmphasis: cards.some(card => /\\*\\*[^*\\n]+\\*\\*/.test(card.innerText)),
                  brokenInternal: [...document.querySelectorAll('[data-id] a[href^="#TW-"]')]
                    .filter(link => !document.getElementById(decodeURIComponent(link.hash.slice(1))))
                    .map(link => link.href)
                })''')
                assert not rendered_copy['rawMarkdown'],'臺灣閱讀頁仍顯示Markdown連結語法：'+path
                assert not rendered_copy['rawEmphasis'],'臺灣閱讀頁仍顯示Markdown粗體語法：'+path
                assert not rendered_copy['brokenInternal'],(path,rendered_copy['brokenInternal'])
                for item_id in ('TW-01-012','TW-01-025','TW-01-033','TW-01-046'):
                    assert page.locator(f'[data-id="{item_id}"] strong').count()>0,(path,item_id,'正文強調未轉成語意化strong元素')
                for source_id,target_id in (
                    ('TW-24-004','TW-16-002'),
                    ('TW-13-038','TW-13-042'),
                    ('TW-13-042','TW-13-038'),
                    ('TW-13-031','TW-13-012'),
                ):
                    assert page.locator(f'[data-id="{source_id}"] a[href="#{target_id}"]').count()>=1,(path,source_id,target_id)
                card=page.locator(f'[data-id="{item["id"]}"]')
                assert card.locator('a').filter(has_text=title).count()==1,'臺灣閱讀頁未顯示讀者用來源標題：'+path
                assert card.locator('a').filter(has_text='本批核對').count()==0,'臺灣閱讀頁仍顯示內部批次文字：'+path
            result['checks'].append('網站、自我檢視與離線HTML的小標順序均與正式runtime一致；全部runtime文章可見，第2章每篇都可搜尋，且來源與站內連結正常。')
            from check_account_contract_browser import check_account_contract_browser
            result['checks'].extend(check_account_contract_browser(page,context,url,review))
            from check_work_thoughts_browser import check_work_thoughts_browser
            result['checks'].extend(check_work_thoughts_browser(page,context,url,review))
            from check_sleep_routines_browser import check_sleep_routines_browser
            result['checks'].extend(check_sleep_routines_browser(page,context,url,review))
            from check_eye_hydration_browser import check_eye_hydration_browser
            result['checks'].extend(check_eye_hydration_browser(page,context,url,review))
            from check_supplements_browser import check_supplements_browser
            result['checks'].extend(check_supplements_browser(page,context,url,review))
            from check_prevention_sleep_browser import check_prevention_sleep_browser
            result['checks'].extend(check_prevention_sleep_browser(page,context,url,review))
            from check_medical_decisions_browser import check_medical_decisions_browser
            result['checks'].extend(check_medical_decisions_browser(page,context,url,review))
            from check_focus_decisions_browser import check_focus_decisions_browser
            result['checks'].extend(check_focus_decisions_browser(page,context,url,review))
            from check_emotional_health_browser import check_emotional_health_browser
            result['checks'].extend(check_emotional_health_browser(page,context,url,review))
            from check_sleep_and_pain_browser import check_sleep_and_pain_browser
            result['checks'].extend(check_sleep_and_pain_browser(page,context,url,review))
            from check_final_ch08_browser import check_final_ch08_browser
            result['checks'].extend(check_final_ch08_browser(page,context,url,review))
            from check_crisis_rights_browser import check_crisis_rights_browser
            result['checks'].extend(check_crisis_rights_browser(page,context,url,review))
            from check_pet_evidence_browser import check_pet_evidence_browser
            result['checks'].extend(check_pet_evidence_browser(page,context,url,review))
            from check_criminal_rights_browser import check_criminal_rights_browser
            result['checks'].extend(check_criminal_rights_browser(page,context,url,review))
            from check_family_property_browser import check_family_property_browser
            result['checks'].extend(check_family_property_browser(page,context,url,review))
            from check_legal_remedies_browser import check_legal_remedies_browser
            result['checks'].extend(check_legal_remedies_browser(page,context,url,review))
            from check_justice_road_browser import check_justice_road_browser
            from check_traffic_fraud_browser import check_traffic_fraud_browser
            from check_newborn_registration_browser import check_newborn_registration_browser
            from check_business_production_browser import check_business_production_browser
            result["checks"].extend(check_business_production_browser(page,context,url,review))
            from check_business_employment_browser import check_business_employment_browser
            result['checks'].extend(check_business_employment_browser(page,context,url,review))
            from check_business_risk_browser import check_business_risk_browser
            result['checks'].extend(check_business_risk_browser(page,context,url,review))
            from check_business_tax_browser import check_business_tax_browser
            result['checks'].extend(check_business_tax_browser(page,context,url,review))
            from check_franchise_registration_browser import check_franchise_registration_browser
            result['checks'].extend(check_franchise_registration_browser(page,context,url,review))
            from check_enterprise_liability_browser import check_enterprise_liability_browser
            result['checks'].extend(check_enterprise_liability_browser(page,context,url,review))
            from check_food_business_browser import check_food_business_browser
            result['checks'].extend(check_food_business_browser(page,context,url,review))
            from check_care_autonomy_browser import check_care_autonomy_browser
            result['checks'].extend(check_care_autonomy_browser(page,context,url,review))
            from check_family_support_fertility_browser import check_family_support_fertility_browser
            result['checks'].extend(check_family_support_fertility_browser(page,context,url,review))
            from check_disability_employment_education_browser import check_disability_employment_education_browser
            result['checks'].extend(check_disability_employment_education_browser(page,context,url,review))
            from check_disability_access_support_browser import check_disability_access_support_browser
            result['checks'].extend(check_disability_access_support_browser(page,context,url,review))
            from check_disability_care_support_browser import check_disability_care_support_browser
            result['checks'].extend(check_disability_care_support_browser(page,context,url,review))
            from check_study_abroad_support_browser import check_study_abroad_support_browser
            result['checks'].extend(check_study_abroad_support_browser(page,context,url,review))
            from check_work_platform_support_browser import check_work_platform_support_browser
            result['checks'].extend(check_work_platform_support_browser(page,context,url,review))
            from check_child_school_support_browser import check_child_school_support_browser
            result['checks'].extend(check_child_school_support_browser(page,context,url,review))
            from check_child_vision_support_browser import check_child_vision_support_browser
            result['checks'].extend(check_child_vision_support_browser(page,context,url,review))
            from check_child_safety_support_browser import check_child_safety_support_browser
            result['checks'].extend(check_child_safety_support_browser(page,context,url,review))
            from check_loss_family_support_browser import check_loss_family_support_browser
            result['checks'].extend(check_loss_family_support_browser(page,context,url,review))
            from check_major_loss_support_browser import check_major_loss_support_browser
            result['checks'].extend(check_major_loss_support_browser(page,context,url,review))
            from check_appearance_safety_browser import check_appearance_safety_browser
            result['checks'].extend(check_appearance_safety_browser(page,context,url,review))
            from check_weight_aesthetics_browser import check_weight_aesthetics_browser
            result['checks'].extend(check_weight_aesthetics_browser(page,context,url,review))
            from check_birth_choices_browser import check_birth_choices_browser
            result['checks'].extend(check_birth_choices_browser(page,context,url,review))
            from check_pregnancy_prevention_browser import check_pregnancy_prevention_browser
            from check_mental_child_protection_browser import check_mental_child_protection_browser
            from check_spinal_care_safety_browser import check_spinal_care_safety_browser
            from check_child_pregnancy_safety_browser import check_child_pregnancy_safety_browser
            from check_internal_link_navigation_browser import check_internal_link_navigation_browser
            result['checks'].extend(check_internal_link_navigation_browser(page, url))
            from check_navigation import check_navigation
            result['checks'].extend(check_navigation(page,context,url,review))
            from check_burns_gas_safety_browser import check_burns_gas_safety_browser
            result['checks'].extend(check_burns_gas_safety_browser(page,context,url,review))
            from check_lipid_exercise_safety_browser import check_lipid_exercise_safety_browser
            result['checks'].extend(check_lipid_exercise_safety_browser(page,context,url,review))
            from check_prevention_rechecks_browser import check_prevention_rechecks_browser
            result['checks'].extend(check_prevention_rechecks_browser(page,context,url,review))
            from check_crisis_symptoms_browser import check_crisis_symptoms_browser
            from check_hiv_prevention_browser import check_hiv_prevention_browser
            from check_risk_response_browser import check_risk_response_browser
            from check_gambling_prep_bone_browser import check_gambling_prep_bone_browser
            from check_ice_tools_crisis_af_browser import check_ice_tools_crisis_af_browser
            from check_hepatitis_confined_food_browser import check_hepatitis_confined_food_browser
            from check_disaster_altitude_trauma_browser import check_disaster_altitude_trauma_browser
            from check_bites_ticks_water_assault_amputation_browser import check_bites_ticks_water_assault_amputation_browser
            from check_pep_fracture_dental_wildlife_browser import check_pep_fracture_dental_wildlife_browser
            from check_mental_occupational_browser import check_mental_occupational_browser
            from check_medical_care_browser import check_medical_care_browser
            from check_medication_diabetes_ltc_browser import check_medication_diabetes_ltc_browser
            from check_hepatitis_prescriptions_contract_browser import check_hepatitis_prescriptions_contract_browser
            from check_bp_supplements_stones_gout_browser import check_bp_supplements_stones_gout_browser
            from check_cancer_eye_gout_care_leave_browser import check_cancer_eye_gout_care_leave_browser
            from check_property_care_recheck_browser import check_property_care_recheck_browser
            from check_medical_access_recheck_browser import check_medical_access_recheck_browser
            from check_medical_rights_recheck_browser import check_medical_rights_recheck_browser
            from check_ch19_employment_rights_browser import check_ch19_employment_rights_browser
            from check_workplace_safety_recheck_browser import check_workplace_safety_recheck_browser
            from check_safety_navigation_browser import check_safety_navigation_browser
            from check_conflict_rescue_rights_browser import check_conflict_rescue_rights_browser
            from check_wills_fraud_medical_recheck_browser import check_wills_fraud_medical_recheck_browser
            result['checks'].extend(check_crisis_symptoms_browser(page,context,url,review))
            result['checks'].extend(check_hiv_prevention_browser(page,context,url,review))
            result['checks'].extend(check_risk_response_browser(page,context,url,review))
            result['checks'].extend(check_gambling_prep_bone_browser(page,context,url,review))
            result['checks'].extend(check_ice_tools_crisis_af_browser(page,context,url,review))
            result['checks'].extend(check_hepatitis_confined_food_browser(page,context,url,review))
            result['checks'].extend(check_disaster_altitude_trauma_browser(page,context,url,review))
            result['checks'].extend(check_bites_ticks_water_assault_amputation_browser(page,context,url,review))
            result['checks'].extend(check_pep_fracture_dental_wildlife_browser(page,context,url,review))
            result['checks'].extend(check_conflict_rescue_rights_browser(page,context,url,review))
            result['checks'].extend(check_wills_fraud_medical_recheck_browser(page,context,url,review))
            result['checks'].extend(check_mental_child_protection_browser(page,context,url,review))
            result['checks'].extend(check_justice_road_browser(page,context,url,review))
            result['checks'].extend(check_traffic_fraud_browser(page,context,url,review))
            result['checks'].extend(check_newborn_registration_browser(page,context,url,review))
            result['checks'].extend(check_pregnancy_prevention_browser(page,context,url,review))
            result['checks'].extend(check_spinal_care_safety_browser(page,context,url,review))
            result['checks'].extend(check_child_pregnancy_safety_browser(page,context,url,review))
            result['checks'].extend(check_safety_navigation_browser(page,context,url,review))
            result['checks'].extend(check_mental_occupational_browser(page,context,url,review))
            result['checks'].extend(check_medical_care_browser(page,context,url,review))
            result['checks'].extend(check_medication_diabetes_ltc_browser(page,context,url,review))
            result['checks'].extend(check_hepatitis_prescriptions_contract_browser(page,context,url,review))
            result['checks'].extend(check_bp_supplements_stones_gout_browser(page,context,url,review))
            result['checks'].extend(check_cancer_eye_gout_care_leave_browser(page,context,url,review))
            result['checks'].extend(check_property_care_recheck_browser(page,context,url,review))
            result['checks'].extend(check_medical_access_recheck_browser(page,context,url,review))
            result['checks'].extend(check_medical_rights_recheck_browser(page,context,url,review))
            result['checks'].extend(check_ch19_employment_rights_browser(page,context,url,review))
            result['checks'].extend(check_workplace_safety_recheck_browser(page,context,url,review))
            from check_ch23_browser import check_ch23_browser
            result['checks'].extend(check_ch23_browser(page,context,url,review))
            from check_ch25_browser import check_ch25_browser
            result['checks'].extend(check_ch25_browser(page,context,url,review))
            from check_medical_assistance_browser import check_medical_assistance_browser
            result['checks'].extend(check_medical_assistance_browser(page,context,url,review))
            from check_vision_embolism_magnet_browser import check_vision_embolism_magnet_browser
            result['checks'].extend(check_vision_embolism_magnet_browser(page,context,url,review))
            from check_atypical_emergency_browser import check_atypical_emergency_browser
            from check_seizure_allergy_choking_browser import check_seizure_allergy_choking_browser
            from check_occup_claim_browser import check_occup_claim_browser
            result["checks"].extend(check_occup_claim_browser(page,context,url,review))
            from check_medication_pressure_browser import check_medication_pressure_browser
            result["checks"].extend(check_medication_pressure_browser(page,context,url,review))
            from check_chemical_infant_browser import check_chemical_infant_browser
            result["checks"].extend(check_chemical_infant_browser(page,context,url,review))
            result["checks"].extend(check_seizure_allergy_choking_browser(page,context,url,review))
            result['checks'].extend(check_atypical_emergency_browser(page,context,url,review))
            from check_field_emergency_browser import check_field_emergency_browser
            result['checks'].extend(check_field_emergency_browser(page,context,url,review))
            from check_emergency_triage_browser import check_emergency_triage_browser
            result['checks'].extend(check_emergency_triage_browser(page,context,url,review))
            from check_job_access_browser import check_job_access_browser
            result['checks'].extend(check_job_access_browser(page,context,url,review))
            from check_ch07_browser import check_ch07_browser
            result['checks'].extend(check_ch07_browser(page,context,url,review))
            from check_ch15_browser import check_ch15_browser
            result['checks'].extend(check_ch15_browser(page,context,url,review))
            from check_ch21_browser import check_ch21_browser
            result['checks'].extend(check_ch21_browser(page,context,url,review))
            from check_ch26_browser import check_ch26_browser
            result['checks'].extend(check_ch26_browser(page,context,url,review))
            from check_ch24_browser import check_ch24_browser
            result['checks'].extend(check_ch24_browser(page,context,url,review))
            from check_weight_nutrition_browser import check_weight_nutrition_browser
            result['checks'].extend(check_weight_nutrition_browser(page,context,url,review))
            from check_decisions_savings_browser import check_decisions_savings_browser
            result['checks'].extend(check_decisions_savings_browser(page,context,url,review))
            from check_health_study_service_browser import check_health_study_service_browser
            result['checks'].extend(check_health_study_service_browser(page,context,url,review))
            from check_service_study_rights_browser import check_service_study_rights_browser
            result['checks'].extend(check_service_study_rights_browser(page,context,url,review))
            from check_career_education_rights_browser import check_career_education_rights_browser
            result['checks'].extend(check_career_education_rights_browser(page,context,url,review))
            from check_public_career_paths_browser import check_public_career_paths_browser
            result['checks'].extend(check_public_career_paths_browser(page,context,url,review))
            from check_venue_safety_followup_browser import check_venue_safety_followup_browser
            result['checks'].extend(check_venue_safety_followup_browser(page,context,url,review))
            from check_vehicle_investment_browser import check_vehicle_investment_browser
            result['checks'].extend(check_vehicle_investment_browser(page,context,url,review))
            from check_consumer_health_browser import check_consumer_health_browser
            result['checks'].extend(check_consumer_health_browser(page,context,url,review))
            from check_investment_risk_browser import check_investment_risk_browser
            result['checks'].extend(check_investment_risk_browser(page,context,url,review))
            from check_household_finance_browser import check_household_finance_browser
            result['checks'].extend(check_household_finance_browser(page,context,url,review))
            from check_food_consumer_browser import check_food_consumer_browser
            result['checks'].extend(check_food_consumer_browser(page,context,url,review))
            from check_consumer_savings_browser import check_consumer_savings_browser
            result['checks'].extend(check_consumer_savings_browser(page,context,url,review))
            from check_consumer_time_browser import check_consumer_time_browser
            result['checks'].extend(check_consumer_time_browser(page,context,url,review))
            from check_daily_time_browser import check_daily_time_browser
            result['checks'].extend(check_daily_time_browser(page,context,url,review))
            from check_habits_decisions_browser import check_habits_decisions_browser
            result['checks'].extend(check_habits_decisions_browser(page,context,url,review))
            from check_work_planning_browser import check_work_planning_browser
            result['checks'].extend(check_work_planning_browser(page,context,url,review))
            from check_planning_decisions_browser import check_planning_decisions_browser
            result['checks'].extend(check_planning_decisions_browser(page,context,url,review))
            from check_financial_insurance_browser import check_financial_insurance_browser
            result['checks'].extend(check_financial_insurance_browser(page,context,url,review))
            from check_family_care_decisions_browser import check_family_care_decisions_browser
            result['checks'].extend(check_family_care_decisions_browser(page,context,url,review))
            from check_family_legal_safety_browser import check_family_legal_safety_browser
            result['checks'].extend(check_family_legal_safety_browser(page,context,url,review))
            from check_digital_service_safety_browser import check_digital_service_safety_browser
            result['checks'].extend(check_digital_service_safety_browser(page,context,url,review))
            from check_platform_digital_rights_browser import check_platform_digital_rights_browser
            result['checks'].extend(check_platform_digital_rights_browser(page,context,url,review))
            from check_employment_digital_rights_browser import check_employment_digital_rights_browser
            result['checks'].extend(check_employment_digital_rights_browser(page,context,url,review))
            from check_consumer_rights_browser import check_consumer_rights_browser
            result['checks'].extend(check_consumer_rights_browser(page,context,url,review))
            from check_disaster_public_safety_browser import check_disaster_public_safety_browser
            result['checks'].extend(check_disaster_public_safety_browser(page,context,url,review))
            from check_child_protection_rights_browser import check_child_protection_rights_browser
            result['checks'].extend(check_child_protection_rights_browser(page,context,url,review))
            from check_chest_abdominal_browser import check_chest_abdominal_browser
            result['checks'].extend(check_chest_abdominal_browser(page,context,url,review))
            page.set_viewport_size({'width':1440,'height':1000});page.goto(url+'source.html',wait_until='domcontentloaded')
            page.wait_for_function("document.querySelectorAll('.card').length === 765",timeout=120000)
            assert page.locator('html').get_attribute('lang')=='zh-TW'
            assert page.locator('#tot').inner_text()=='765';assert page.locator('.sec-block').count()==34
            assert not page.locator('#tip-mask').count()
            page.screenshot(path=str(review/'desktop-zh-TW.png'),animations='disabled')
            page.locator('#q').fill('密碼')
            page.wait_for_function("Number(document.getElementById('cnt').textContent)>0 && Number(document.getElementById('cnt').textContent)<765")
            page.locator('#q').fill('');page.wait_for_function("Number(document.getElementById('cnt').textContent)===765")
            page.locator('.chips[data-dim="grade"] button[data-v="A"]').click();page.wait_for_function("Number(document.getElementById('cnt').textContent)===495")
            page.locator('#reset').click();page.locator('#theme').click()
            page.screenshot(path=str(review/'desktop-dark-zh-TW.png'),animations='disabled')
            assert page.locator('.doc-links a[href*="/blob/main/docs/"]').count()==0
            assert '要找台灣生活中的實際做法' in page.locator('.doc-links').inner_text()
            assert page.locator('#q').get_attribute('placeholder') == '搜尋原作內容'
            assert '搜索條目' not in page.content()
            doc=page.locator('.card a[href*="/blob/main/docs/"]').first;assert doc.count()==1
            doc.click();page.locator('#doc-mask').wait_for(state='visible')
            page.wait_for_function("document.getElementById('dm-doc').textContent.trim().length>100")
            assert '404' not in page.locator('#dm-doc').inner_text()[:100];page.locator('#dm-x').click()
            result['checks'].append('原作桌機來源稿：765條／34章、搜尋、分級、重設、深色模式、原作延伸閱讀彈窗及臺灣版閱讀分流。')
            page.set_viewport_size({'width':390,'height':844});page.goto(url+'source.html',wait_until='domcontentloaded')
            page.wait_for_function("document.querySelectorAll('.card').length === 765",timeout=120000)
            page.locator('#menu').click();assert 'open' in (page.locator('#sidebar').get_attribute('class') or '')
            page.screenshot(path=str(review/'mobile-zh-TW.png'),animations='disabled');result['checks'].append('原作來源稿手機側欄操作。')
            page.goto(url+'selfcheck.html',wait_until='domcontentloaded');page.wait_for_selector('.q')
            assert page.locator('html').get_attribute('lang')=='zh-TW';page.locator('.seg button.yes').first.click()
            assert page.locator('.seg button.yes').first.get_attribute('aria-pressed')=='true'
            source_preview=Path(os.environ.get('TW_SOURCE_PREVIEW',ROOT/'dist/tw-source-preview.html'))
            page.set_viewport_size({'width':1440,'height':1000});page.goto(source_preview.as_uri(),wait_until='domcontentloaded')
            page.wait_for_function("document.querySelectorAll('.card').length === 765",timeout=120000)
            result['checks'].append('明確指定的離線來源預覽：765條完整內嵌。')
        context.close();browser.close()
    result['errors']=errors;(review/'browser-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    if errors:raise RuntimeError('瀏覽器JavaScript錯誤：'+'\n'.join(errors))
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--render',action='store_true');parser.add_argument('--browser',action='store_true');parser.add_argument('--audit',action='store_true');args=parser.parse_args()
    if args.render or args.browser:run(args.render,args.browser)
    elif args.audit:audit_assets(False)
    else:parser.error('請指定--render、--browser或--audit')

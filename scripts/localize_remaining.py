#!/usr/bin/env python3
"""Targeted Russian UI localization. Run from Reactor root; defaults to dry run."""
import argparse
import ast
import re
from pathlib import Path
import shutil

UI = {
'Fetches the page from your IP':'Открывает страницу с вашего IP-адреса',
'Only known shorteners are ever fetched':'Открываются только известные сервисы сокращения ссылок',
'Reads your clipboard while on. Only URLs are kept.':'При включении читает буфер обмена. Сохраняются только URL.',
'Reporting address':'Адрес отправителя жалоб',
'vendor forms, complaint From:, Gmail compose':'Формы сервисов, адрес отправителя, черновики Gmail',
'automatic blocklist submission':'Автоматическая отправка в сервисы блокировки',
'no key needed, already working':'Ключ не требуется',
'urlscan.io key':'Ключ urlscan.io','VirusTotal key':'Ключ VirusTotal','Google Safe Browsing key':'Ключ Google Safe Browsing',
'auto-submits a public scan, and community verdicts in status checks':'Публичное сканирование и оценки сообщества при проверке статуса',
'submits the URL, and engine counts in status checks':'Отправка URL и результаты антивирусных проверок',
 'tells you whether Chrome is warning victims yet':'Проверяет наличие предупреждений Chrome',
 'sends the complaint emails automatically':'Автоматическая отправка писем с жалобами',
 'Live monitor':'Мониторинг ресурсов','Local reporting channels':'Местные каналы реагирования','Desktop notifications':'Уведомления рабочего стола','CT watch':'Мониторинг сертификатов','Clipboard watch':'Мониторинг буфера обмена',
 're-checks every open case on a timer':'Периодически проверяет открытые дела',
 "adds your country's CERT, regulator and police channels":'Добавляет национальные каналы CERT, регуляторов и полиции',
 'tells you when a site is blocked, taken down, or ICANN-ready':'Сообщает о блокировке, прекращении работы или возможности обращения в ICANN',
 'spots lookalike domains from public certificate logs, before the SMS arrives':'Ищет похожие домены в публичных журналах сертификатов',
 'spots a phishing link the moment you copy it':'Обнаруживает подозрительную ссылку при копировании',
 'toggle it on below':'Включите ниже','pick your country in Settings':'Выберите страну в настройках','macOS only; toggle on the Report tab':'Только macOS; включите на вкладке подачи жалоб',
 'toggle on the Report tab and set the brands you get spoofed':'Включите на вкладке подачи жалоб и укажите ключевые слова бренда',
 'toggle on the Report tab; reads your clipboard, keeps only URLs':'Включите на вкладке подачи жалоб; сохраняются только URL',
 'optional — the Gmail/mail-app compose links do this by hand':'Необязательно: можно использовать черновики Gmail или почтовой программы',
 'last sweep ${new Date(d.last_sweep).toLocaleTimeString()}':'Последняя проверка ${new Date(d.last_sweep).toLocaleTimeString()}',
 'emailed automatically':'Отправка по электронной почте','web form — you fill it':'Веб-форма — заполните вручную','phone — you call':'Телефон — позвоните самостоятельно',
 'SMTP is configured as ${esc(smtpUser)} — it will not match this From address. Use the compose links instead.':'SMTP настроен для ${esc(smtpUser)}. Адрес отправителя не совпадает. Используйте ссылки на черновики.',
 'a browser window is opening — sign in to your Google accounts there if asked':'Открывается окно браузера. При необходимости войдите в аккаунты Google',
 '— wrong? just type over the number':'— неверно? Введите нужный номер',
 'brand unknown':'Бренд не определён','already reported':'Жалоба уже подавалась','was ${esc(t.original)}':'Исходная ссылка: ${esc(t.original)}','Use as single target':'Выбрать этот ресурс','Report all checked':'Подать жалобы на выбранные ресурсы',
 'preview only — nothing sent':'Предпросмотр — ничего не отправлено','verify it':'Проверьте результат','CAPTCHA — you':'CAPTCHA — вручную',
 'learned ${t.learned}':'Сохранено действий: ${t.learned}','knows ${t.recipe_steps}':'Шагов в сценарии: ${t.recipe_steps}','(stage ${t.stage})':'(этап ${t.stage})',
 'querying certificate logs… (crt.sh can take a minute)':'Проверка журналов сертификатов… (crt.sh может отвечать около минуты)',
 'last scan ${esc(new Date(meta.last_scan).toLocaleString())}':'Последнее сканирование: ${esc(new Date(meta.last_scan).toLocaleString())}',
 ' · searched ${esc(searched)}':' · Поиск: ${esc(searched)}','Link on your clipboard':'Ссылка в буфере обмена','Use it':'Использовать','Combined registrar complaint':'Объединённая жалоба регистратору',
 'live, but flagged':'Доступен, но отмечен сервисами','not enough evidence':'Недостаточно доказательств','not checked':'Не проверено','ICANN complaint now allowed':'Можно подать обращение в ICANN','ICANN after ${due.toLocaleString()}':'Обращение в ICANN после ${due.toLocaleString()}',
 'Vendor forms':'Формы сервисов','${c.emails_sent} of ${c.emails_total} marked sent':'Отмечено отправленными: ${c.emails_sent} из ${c.emails_total}',
 'Site status':'Состояние ресурса','Check status':'Проверить состояние','Check + fetch the page':'Проверить и открыть страницу','Fetches the page from your own IP':'Открывает страницу с вашего IP-адреса',
 'ICANN escalation':'Эскалация в ICANN','Evidence bundle':'Пакет доказательств','Direct fetch':'Прямое обращение к ресурсу','nameservers moved':'DNS-серверы изменились','scan report':'Отчёт сканирования','phishing interstitial':'Предупреждение о фишинге','Status signals':'Признаки состояния',
 'Nothing here contacts the phishing site':'Эти проверки не обращаются к исследуемому сайту',
 ', except the direct fetch you asked for':', кроме запрошенного прямого открытия', ' — the scammer never sees your IP':' — без прямого обращения с вашего IP-адреса',
 'Full case details':'Подробности дела','clicked, unverified':'Нажато, не подтверждено','not submitted':'Не отправлено',
 'Captured by urlscan.io, so you never loaded the page yourself.':'Снимок получен через urlscan.io, без прямого открытия страницы.',
 'page screenshot':'Скриншот страницы','full scan report':'Полный отчёт сканирования','Status over time':'История состояния',
 'building the bundle, fetching the capture…':'Формирование пакета доказательств…','Saved at':'Сохранено в','Back to case details':'Вернуться к делу','Open the ICANN abuse report form':'Открыть форму обращения в ICANN','Not ready yet:':'Пока не готово:',
}
# Only in literal HTML display text, not JS logic or data values.
TAGS={'done':'Готово','Forget':'Удалить сценарий','Not phishing':'Не фишинг','auto':'Автоматически','manual':'Вручную','none':'Нет данных','pinned':'Закреплён'}
# Exact known Python string values only. Avoid status tokens and English complaint bodies.
PYTHON={
 'server.py': {k:UI[k] for k in ['Reporting address','vendor forms, complaint From:, Gmail compose','automatic blocklist submission','no key needed, already working','urlscan.io key','VirusTotal key','Google Safe Browsing key','auto-submits a public scan, and community verdicts in status checks','submits the URL, and engine counts in status checks','tells you whether Chrome is warning victims yet','sends the complaint emails automatically','optional — the Gmail/mail-app compose links do this by hand','Live monitor','re-checks every open case on a timer','toggle it on below','Local reporting channels',"adds your country's CERT, regulator and police channels",'pick your country in Settings','Desktop notifications','tells you when a site is blocked, taken down, or ICANN-ready','macOS only; toggle on the Report tab','CT watch','spots lookalike domains from public certificate logs, before the SMS arrives','toggle on the Report tab and set the brands you get spoofed','Clipboard watch','spots a phishing link the moment you copy it','toggle on the Report tab; reads your clipboard, keeps only URLs']},
 'sites.py':{
 'URL is pre-filled. Tick the CAPTCHA, click Submit Report.':'URL заполнен. Пройдите CAPTCHA и нажмите Submit Report.',
 "Pick threat type 'Phishing', tick CAPTCHA, Submit.":'Выберите тип угрозы Phishing, пройдите CAPTCHA и нажмите Submit.',
 "After the rating loads, click the pencil / 'Request Reclassification', pick Phishing, enter your email, Submit.":'После загрузки оценки нажмите значок карандаша или Request Reclassification, выберите Phishing, введите email и нажмите Submit.',
 "Click 'Check URL', then 'Request a Reclassification' -> Phishing.":'Нажмите Check URL, затем Request a Reclassification и выберите Phishing.',
 'URL box is filled. Solve CAPTCHA, click Submit.':'Поле URL заполнено. Пройдите CAPTCHA и нажмите Submit.',
 'Already sent via their API by this tool - only use this tab if the API said SKIP/FAIL.':'Используйте эту вкладку, если отправка через API завершилась статусом SKIP/FAIL.',
 "Search the URL, then 'Request Change' -> suggest category Phishing.":'Найдите URL, затем нажмите Request Change и предложите категорию Phishing.',
 'URL + your email filled. Tick CAPTCHA, Submit.':'URL и email заполнены. Пройдите CAPTCHA и нажмите Submit.',
 "Click Check, then 'Give Feedback' -> request category Disease Vector / Phishing.":'Нажмите Check, затем Give Feedback и запросите категорию Disease Vector / Phishing.',
 "This is Bitdefender's instructions page - no direct form. Follow it, or mail the URL to submit@bitdefender.com.":'Это страница инструкций Bitdefender, прямой формы нет. Следуйте инструкциям или отправьте URL на submit@bitdefender.com.',
 "Enter URL, Check URL, then 'Submit URL for review' with category Phishing.":'Введите URL, нажмите Check URL, затем Submit URL for review и выберите Phishing.',
 "Accept their terms, look up, then 'Submit a Dispute' -> Phishing + your email.":'Примите условия, проверьте URL, затем нажмите Submit a Dispute, выберите Phishing и укажите email.',
 'URL + email filled. Solve CAPTCHA, Submit.':'URL и email заполнены. Пройдите CAPTCHA и нажмите Submit.',
 'Lookup is free; submitting a verdict needs a free Kaspersky account. Otherwise mail the URL to newvirus@kaspersky.com.':'Проверка бесплатна; для отправки оценки нужен аккаунт Kaspersky. Альтернатива — письмо на newvirus@kaspersky.com.',
 "Check the reputation, then use the 'Submit a Dispute' / support link at talosintelligence.com/reputation_center/support.":'Проверьте репутацию и воспользуйтесь Submit a Dispute или ссылкой поддержки talosintelligence.com/reputation_center/support.',
 },
 'intake.py':{'asks you to verify':'Требование подтверждения','threatens account suspension':'Угроза блокировки аккаунта','fake security alert':'Поддельное предупреждение безопасности','manufactured urgency':'Искусственная срочность','fishing for a code or password':'Запрос кода или пароля','bait offer':'Приманка в виде предложения','fake delivery':'Поддельная доставка','pushes a link':'Побуждение перейти по ссылке','shortened link — expansion skipped':'Сокращённая ссылка — раскрытие пропущено','shortener did not redirect':'Сервис сокращения не выполнил перенаправление'},
}
PYTHON['server.py'].update({'starting browser…':'Запуск браузера…','A browser session is already open. Close it first.':'Сеанс браузера уже открыт. Сначала закройте его.','Notifications are working':'Уведомления работают','bad json':'Некорректный JSON','no such case':'Дело не найдено','no browser session open':'Нет открытого сеанса браузера','detection already running':'Определение профилей уже выполняется','close the vendor browser session first — detection needs the same browser profile':'Сначала закройте браузер форм: для определения профилей нужен тот же профиль браузера','URL must start with http:// or https://':'URL должен начинаться с http:// или https://','free at urlscan.io/user/signup → Settings':'Бесплатно: urlscan.io/user/signup → Settings','free at virustotal.com → your profile → API key':'Бесплатно: virustotal.com → профиль → API key','console.cloud.google.com → enable Safe Browsing API → create API key':'console.cloud.google.com → включите Safe Browsing API → создайте ключ'})

def py_replace(source, mapping):
    # AST offsets are UTF-8 byte offsets, including non-ASCII source.
    raw=source.encode('utf-8'); lines=raw.splitlines(keepends=True)
    offsets=[0]
    for line in lines: offsets.append(offsets[-1]+len(line))
    tree=ast.parse(source); edits=[]
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and isinstance(node.value,str) and node.value in mapping:
            # Never rewrite literal chunks inside f-strings.
            if any(isinstance(p,ast.JoinedStr) and node in p.values for p in ast.walk(tree)): continue
            a=offsets[node.lineno-1]+node.col_offset; b=offsets[node.end_lineno-1]+node.end_col_offset
            edits.append((a,b,repr(mapping[node.value]).encode('utf-8')))
    for a,b,v in sorted(edits,reverse=True): raw=raw[:a]+v+raw[b:]
    result=raw.decode('utf-8'); ast.parse(result)
    return result,len(edits)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--apply',action='store_true'); args=parser.parse_args()
    root=Path.cwd()
    if not (root/'ui.html').is_file(): parser.error('Запустите из каталога Reactor')
    for filename in ['ui.html',*PYTHON]:
        p=root/filename
        if not p.exists(): print('Пропущен:',filename); continue
        old=p.read_text(encoding='utf-8'); new=old; count=0
        if filename=='ui.html':
            for a,b in sorted(UI.items(),key=lambda item:-len(item[0])):
                # Restrict plain phrases to known display contexts; templates with ${...} are explicit.
                if '${' in a or a.startswith(('Nothing here contacts',', except',' — the scammer')):
                    count+=new.count(a); new=new.replace(a,b); continue
                pattern=r'(?<=>)'+re.escape(a)+r'(?=<)|(?<=\x27)'+re.escape(a)+r'(?=\x27)|(?<=\x22)'+re.escape(a)+r'(?=\x22)'
                # Some short labels may also be internal values: only replace in HTML text.
                if a in {'not checked','not enough evidence','already reported','brand unknown','verify it','not submitted','clicked, unverified'}:
                    pattern=r'(?<=>)'+re.escape(a)+r'(?=<)'
                new,n=re.subn(pattern,lambda m:b,new); count+=n
            for a,b in TAGS.items():
                new,n=re.subn(r'(?<=>)'+re.escape(a)+r'(?=<)',lambda m:b,new); count+=n
        else: new,count=py_replace(old,PYTHON[filename])
        print(f'{filename}: {count} замен')
        if args.apply and new!=old:
            backup=p.with_name(p.name+'.remaining-ru.bak')
            if not backup.exists(): shutil.copy2(p,backup)
            p.write_text(new,encoding='utf-8')
    if not args.apply: print('Предпросмотр. Для записи используйте --apply.')

if __name__=='__main__': main()

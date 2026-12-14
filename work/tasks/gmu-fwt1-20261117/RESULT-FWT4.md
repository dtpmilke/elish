# FWT4: аппаратная проверка IRQ-наблюдения, 18.11.2026

**Метка работает на железе, HFI ещё не исправлен. p1x восстановлен, планшет в Android.**

Собрана и независимо проверена пара с одинаковым extent прошивки: control pass-through и journal stub. Stub пишет существующий event21/a48464934/b=rawINFO через штатный logger22a4, сохраняет регистры/APSR/BASEPRI. Нового RAM-счётчика нет. Logger делает MMIO timer/ring-head и может запланировать PendSV; измерение влияет на исполнение.

Подписи controlAA747AF83599B2ABF66911606A315A477BC0BDF0 и journalF928E9904AA48FDECD2010069BFD94B99619A8F9 проверены osslsigncode и Authenticode на планшете, signature-only PE diff подтверждён. Источники/verify scripts/review: logger-review/REPORT.md, buffer-review/REPORT.md, FWT4-SIGNED.json.

## A: control

Прошёл HOBS/VOTE/POLL. HFI capture поздний: Htimeout8/start4, pendingseq4e(BW3)/4f(perf9), Q1drained, Q2empty. Полный ring1024. Initial-stop CRLF отказ и дополнительный disabledFST BRK дали длительные паузы; время отказа нельзя непосредственно сравнивать сB. Истинный producerhead не снят, локальная ротация78 условная; ACK4d отдельно подтверждён Q1. См. RESULT-FWT4A.md, buffer-review/FWT4A-LOG.md.

## B: journal

Ранний старт прошёл. Первое пойманное событие — renderSMMU FAR9_005d0000, FSR402, FSYNR050003/FSYNR1=1. Это не ранний FARc000 из FWT1. Fault buffer/стек/3кольца сохранены fwt4b-20261118; автоматический capture проверил ACK/размеры, снял обе остановочные точки12/14 и продолжил выполнение. Отдельного HFI-съёма на первом таймауте не было.

После reset снят ручной snapshot fwt4b-post-20261118 с подтверждённым break-in; завершён маркером SNAPSHOT_OK_NOT_A_TIMEOUT_CAPTURE и проверкой всех7размеров, затем g. Htimeout4/start26, pendingseq136/137/138, Q1drained, Q2cursor14drained, но retained Q2 содержит GmuPwrGxBwVote: отсутствие непрочитанных сообщений не означает отсутствие ошибок.

Независимый побайтовый разбор установил **59 конкретных пар marker slotN→RX slotN+1 mod1024**, всеINFO1, лишних/unmatched событий в retained-окне нет. Примеры marker234→RX235seqfb,1019→1020seq128,221→222seq135. ACK135 error0 отдельно подтверждён bytesQ1. Это подтверждает выполнение наблюдателя и получение Q0 в этих59эпизодах. Потеря doorbell136/остановка CM3/остановка logger доcommit ещё не разделены: нет независимого признака исполнения, producerhead и снимка до первого reset. См. logger-review/FWT4B-RUNTIME.md и независимый review_fwt4b_runtime.py.

## Отладочная процедура и экран

Изолированный prep-кандидат выявил реальные CRLF и repeated`kd> kd>` несовпадения nonce regex; отказ происходил до пресета/g. A recovered на freshwrapperbanner/PID+nonce+realbreak, B recovered на СОХРАНЁННЫХ baseline/token и realbreak, ACK28безForce. Исправления и35helper/9integration cases в kd-initial-review, productiontools не заменялись. A180сек окно закончилось доqcdx, продолжено с cursor; B600сек. Ложный FST BRK вA сохранён и продолжен; вB observer допускает автоматическое продолжение только при подтверждённом disabledbp8 и исходной инструкцииPC. Нельзя считать A/B чистым тайминговым сравнением.

Пользователь сообщил логотип ProjectSilicium в14:17, когда B ещё стоял на начальном ядре/начинал загрузку. Это наблюдение доqcdx, не подтверждение результата панели после GPU start. Последующего наблюдения панели нет.

## Откат и текущая база

Обе стороны Cancel Start4/flush/override absent и штатный shutdown. A rollback→p1x выполнен доB apply. ПослеB отдельная служебная Windows: Rollback journal→p1x1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931 Valid Start4 flush, резерв journal0b56290988fe4b4a91341df7d6fbc5ba. Штатный Android sys.boot_completed1: work/runs/fwt4-final-20261118-android.log. **На выходе Android, p1x, GPU-autostartoff.**

Сырые артефакты work/runs/fwt4a*,fwt4b*,fwt4b-post*. Два предложенных tail-counter варианта отвергнуты: cached visibility либо существующая BSS; явное расширение log backing пока NOTREADY (buffer-review/EXPLICIT-STORAGE-SCOUT.md).

Параллельно подготовлен, но НЕ подписан и НЕ установлен трёхсловный A650 retention-policy кандидат: retention-candidate/PATCH.json и retention-review/ARTIFACT-REVIEW.md, unsignedSHA2563c010c9c48591a48c682d1e8101ef82c9cba2b989c04b5ede4211b7c897e5942. Это отдельный следующий эксперимент, не результат FWT4.

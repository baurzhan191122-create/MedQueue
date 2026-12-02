from medqueue.triage import suggest_specialist


def test_red_flags_trigger_emergency():
    r = suggest_specialist("Кеудем қатты ауырып, тыныс ала алмай жатырмын")
    assert r["emergency"] is True and r["role"] is None


def test_child_goes_to_pediatrician():
    assert suggest_specialist("Баламның көзі қызарып кетті")["role"] == "Педиатр"


def test_specific_specialists():
    assert suggest_specialist("Терімде қышитын бөртпе шықты")["role"] == "Дерматолог"
    assert suggest_specialist("Көзім бұлыңғыр көреді")["role"] == "Офтальмолог"
    assert suggest_specialist("Қан қысымым жиі көтеріледі")["role"] == "Кардиолог"
    assert suggest_specialist("Часто болит голова и бессонница")["role"] == "Невропатолог"


def test_unknown_text_falls_back_to_therapist():
    r = suggest_specialist("Жалпы тексеруден өткім келеді, бірақ не керек екенін білмеймін")
    assert r["role"] == "Терапевт"


def test_api_triage(client):
    assert client.post("/api/triage", json={"text": "аа"}).status_code == 400
    r = client.post("/api/triage", json={"text": "Терімде бөртпе пайда болды"}).json
    assert r["role"] == "Дерматолог" and r["doctors"][0]["id"] == 6


def test_kazakh_morphology_and_false_friends():
    # v2: дауыссыздың алмасуы (жүрек→жүрегім), «жүрек айну» және «бала кезім» тұзақтары
    assert suggest_specialist("Жүрегім кейде қатты соғып кетеді")["role"] == "Кардиолог"
    assert suggest_specialist("Жүрегім айнып, құсқым келеді")["role"] == "Терапевт"
    assert suggest_specialist("Бала кезімнен көзім нашар көреді")["role"] == "Офтальмолог"
    assert suggest_specialist("Ұлым 10 жаста, тамағы ауырады")["role"] == "Педиатр"


def test_combined_red_flags():
    assert suggest_specialist("Болит в груди, давит, отдает в левую руку")["emergency"] is True

import os, sys, re
import json
from bs4 import BeautifulSoup, NavigableString

CONFIG_FILE = "config.json"  # stores the last save_path

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4)

def get_path(setting_name, prompt, expect_file=False):
    config = load_config()
    current_path = config.get(setting_name)

    def path_exists(p):
        return os.path.isfile(p) if expect_file else os.path.isdir(p)

    if current_path and path_exists(current_path):
        while True:
            use_last = input(f"Use {setting_name.replace('_', ' ')}: {current_path}? (Y/N): ").strip().lower()
            if use_last in ("y", "yes", "Y"):
                return current_path
            elif use_last in ("n", "no", "N"):
                break
            else:
                print("Please enter 'Y' or 'N'. Try again.")

    new_path = input(f"Enter new {prompt}: ").strip('"')

    # Validate depending on type
    while not path_exists(new_path):
        type_str = "file" if expect_file else "directory"
        print(f"ERROR: Nonexistent {type_str}. Try again.")
        new_path = input(f"Enter new {prompt}: ").strip('"')

    # Save and return
    config[setting_name] = new_path
    save_config(config)
    return new_path

# Read input file and store to str
def read_file(log):
    print("Looking for file...")
    if not os.path.exists(log):
        print(f"ERROR: File '{log}' not found. Exiting program...")
        sys.exit()
    else:
        print(f"Reading File '{log}'...")
        with open(log, "r", encoding="utf-8") as file:
            log = file.read()
        return log

# Create output file
def create_file(save_path, log, title):
    print("Creating output file...")
    title = title + ".html"
    new_file_path = os.path.join(save_path, title)
    with open(new_file_path, "w", encoding="utf-8") as file:
        file.write(log)
    print("Reformatted log successfully created.")
    
# Parse string into list of cards
def parse_file(log):
    print("Parsing file...")
    content = []
    soup = BeautifulSoup(log, 'html.parser')
    all_lis = soup.find_all("li")
    outer_lis = [li for li in all_lis if li.find_parent("li") is None]
    for li in outer_lis:
        content.append(str(li))
    print(f"File parsed successfully. There are {len(content)} cards in this log.")
    return content

# Determine card type
def card_type(card_item):
    soup = BeautifulSoup(card_item, 'html.parser')
    if "HP 업데이트 되지 않음" in soup.text:
        return "Damage Application Card"
    elif soup.find(class_="monks-tokenbar savingthrow chat-card"):
        return "Duplicate Saving Throw Card"
    elif soup.find(class_="dnd5e2 chat-card midi-chat-card item-card"):
        return "Midi Roll Card"
    elif soup.find(class_="dnd5e chat-card item-card midi-qol-item-card"):
        return "Midi Item Card"
    elif soup.find(class_="dnd5e2 chat-card item-card"):
        return "Midi Roll Card"
    elif soup.find(class_="dice-roll"):
        return "Regular Roll Card"
    else:
        return "Chat Card"
    
# 기본 지문카드 데이터
# card_data = ['Chat Card', 'Speaker', 'Message']
# Includes: 시스템 메세지 (휴식, HP변동), 귓말
def chatcard(card_item):
    soup = BeautifulSoup(card_item, 'html.parser')
    card_data = ["Chat Card"]

    # 시스템 메세지 - 휴식
    target_phrases = ["긴 휴식 (새로운 하루)", "짧은 휴식 (1 시간)"]
    flavor_text_span = soup.find("span", class_="flavor-text")
    if flavor_text_span and any(phrase in flavor_text_span.get_text() for phrase in target_phrases):
        card_data.append("시스템")
        message_content = soup.find("div", class_="message-content")
        if message_content:
            paragraph_text = message_content.get_text(strip=True)  # Extract text and remove excess whitespace
            card_data.append(paragraph_text)  # Append to card_data list
    
    # 시스템 메세지 - HP변동
    hm_message_div = soup.find("div", class_=lambda c: c and c.startswith("hm-message"))
    if hm_message_div:
        card_data.append("시스템")
        span = hm_message_div.find("span")
        if span:
            original_text = span.get_text(strip=True)
            patterns = [
                (r"(.+) takes (\d+) damage", r"\1 HP -\2"),
                (r"(.+) gains (\d+) temp HP", r"\1 임시HP +\2"),
                (r"(.+) heals (\d+) HP", r"\1 HP +\2"),
                (r"(.+) gains (\d+) max HP", r"\1 최대HP +\2")
            ]
            for pattern, replacement in patterns:
                modified_text = re.sub(pattern, replacement, original_text)
                if modified_text != original_text:  # If transformation occurred, save and break
                    card_data.append(modified_text)
                    break
    
    # 시스템 메세지 - 죽음 내성
    target_phrase = "3회의 죽음 내성 굴림에"
    div_span = soup.find("div", class_="message-content")
    if div_span and target_phrase in div_span.get_text():
        card_data.append("시스템")
        message_content = soup.find("div", class_="message-content")
        if message_content:
            paragraph_text = message_content.get_text(strip=True)  # Extract text and remove excess whitespace
            card_data.append(paragraph_text)  # Append to card_data list

    # 귓말
    whisper_li = soup.find("li", class_=lambda c: c and "whisper" in c.split())
    if whisper_li:
        sender = whisper_li.find("h4", class_="message-sender")
        sender_text = sender.get_text(strip=True) if sender else "Unknown"

        # Extract recipient name from <span class="whisper-to">
        recipient = whisper_li.find("span", class_="whisper-to")
        if recipient:
            text = recipient.get_text(strip=True).replace("To: ","")
            recipient_text = text.split(",")[0].strip()
        else:
            recipient_text = "???"
        if recipient_text == "보리밥": recipient_text = "드라로로"
        if recipient_text == "미도": recipient_text = "이그렌"
        if recipient_text == "막가": recipient_text = "룩"
        if recipient_text == "베소": recipient_text = "마샬"
        whisper_person = f"{sender_text} > {recipient_text}"

        message_content = whisper_li.find("div", class_="message-content")
        if message_content:
            for roll in message_content.find_all("a", class_="inline-roll inline-result"):
                roll_text = roll.get_text(strip=True)
                roll.replace_with(NavigableString(f"[[{roll_text}]]"))

        whisper_text = message_content.get_text(strip=True) if message_content else ""

        # Append extracted values to card_data
        card_data.append(whisper_person)
        card_data.append(whisper_text)
        card_data[0] = "Whisper Card"

    # 기본 메세지
    else:
        # Extract title text
        title_span = soup.find("h4", class_="message-sender")
        title_text = title_span.get_text(strip=True) if title_span else ""

        # Extract message-content text
        message_div = soup.find("div", class_="message-content")

        if message_div:
            for roll in message_div.find_all("a", class_="inline-roll inline-result"):
                roll_text = roll.get_text(strip=True)
                roll.replace_with(NavigableString(f"[[{roll_text}]]"))
                
            for img in message_div.find_all("img"):
                src = img.get("src")
                if src:
                    image_link = src
                    card_data.append(title_text)
                    card_data.append(f'<img src="{image_link}" width="300">')
                    return card_data

        message_text = message_div.get_text(strip=True, separator = ' ') if message_div else ""

        if title_text and message_text:
            card_data.append(title_text)
            card_data.append(message_text)

        else:
            card_data.append("ERROR SPEAKER")
            card_data.append("ERROR MESSAGE")

    return card_data

# 기본 지문카드 HTML
def chatcard_reformat(card_data, previous_card, portrait_path):
    # Error default state
    card_html = f"""
        <div class="message general you" style="font-family: Pretendard-Regular, sans-serif; padding: 5px 10px; margin: 5px 0; border-radius: 4px; background-color: #FFABAB; color: #000000; font-size: 16px; max-width: 200px; line-height: 1.25em;"> ERROR</div>"
        """
    # merge cards
    samespeaker = False
    if previous_card[0] == card_data[0] and previous_card[1] == card_data[1]:
        samespeaker = True

    # 인라인 굴림 추가
    inline_span_start = '<span style="font-family: Pretendard-Regular, sans-serif; padding: 2px 5px; margin: 0px; border: 1px solid #999999; outline: none; background: rgba(255, 255, 255, 0.4); font-weight: bolder; cursor: help; font-size: 1.1em;" class="inlinerollresult showtip tipsy-n-right">'
    inline_span_end = '</span>'
    card_data[2] = re.sub(
        r"\[\[(.*?)\]\]",
        lambda m: f"{inline_span_start}{m.group(1)}{inline_span_end}",
        card_data[2]
    )

    # 일반 지문
    if card_data[0] == "Chat Card":
        # DM 지문
        if card_data[1] == "DM":
            card_html = '<div class="message general you" style="font-family: Pretendard-Regular, sans-serif; padding: 0px 5px 6px 45px; margin: 0px; border: none; outline: none; position: relative; line-height: 1.25em; background: #dddddd; color: #404040; font-size: 16px;">'
            if not samespeaker:
                card_html += f"""
                <div class="spacer" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px -5px 8px -45px; border: none; outline: none; background-color: #e1e1e1; height: 1px;">&nbsp;</div>
                <div class="avatar" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; position: absolute; top: 0.2rem; left: 5px; width: 28px; height: 28px; align-items: stretch;" aria-hidden="true">
                    <img style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; width: 28px; height: 28px; object-fit: cover; border-radius: 0%;" src="REPLACEIMG" />
                </div>
                <span style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; font-weight: bold; position: relative; display: inline-block; left: -5px; vertical-align: top;" class="by">
                {card_data[1]}:</span>
                """
            card_html += f"{card_data[2]}</div>"

        # 시스템 메세지
        elif card_data[1] == "시스템":
            if ":" in card_data[2]:
                temp1 = card_data[2].split(":")[0].strip()
                temp2 = card_data[2].split(":")[1].strip()

                card_html = '<div class="message general system" style="font-family: Pretendard-Regular, sans-serif; padding: 0px 5px 6px 45px; margin: 0px; border: none; outline: none; position: relative; line-height: 1.25em; background-color: rgba(45, 45, 45, 0); color: #9b9b9b; font-size: 16px;">'
                if not samespeaker:
                    card_html += f"""
                    <div class="spacer" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px -5px 8px -45px; border: none; outline: none; background-color: #e1e1e1; height: 1px;">&nbsp;</div>
                    <div class="avatar" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; position: absolute; top: 0.2rem; left: 5px; width: 28px; height: 28px; align-items: stretch;" aria-hidden="true">
                        &nbsp;</div>
                    <span style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; font-weight: bold; position: relative; display: inline-block; left: -5px; vertical-align: top;" class="by">
                    {temp1}:</span>
                    """
                card_html += f"{temp2}</div>"
            else:
                card_html = '<div class="message general system" style="font-family: Pretendard-Regular, sans-serif; padding: 0px 5px 6px 40px; margin: 0px; border: none; outline: none; position: relative; line-height: 1.25em; background-color: rgba(45, 45, 45, 0); color: #9b9b9b; font-size: 16px;">'
                if not samespeaker:
                    card_html += """
                    <div class="spacer" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px -5px 8px -45px; border: none; outline: none; background-color: #e1e1e1; height: 1px;">&nbsp;</div>
                    <div class="avatar" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; position: absolute; top: 0.2rem; left: 5px; width: 28px; height: 28px; align-items: stretch;" aria-hidden="true">
                        &nbsp;</div>
                    """
                card_html += f"{card_data[2]}</div>"

        elif card_data[1] == "#CGMP_DESCRIPTION":
            card_html = f"""
            <div class="message desc" style="font-family: Pretendard-Regular, sans-serif; padding: 0px 5px 6px 15px; margin: 0px; border: none; outline: none; position: relative; line-height: 1.25em; font-style: italic; font-weight: bold; text-align: center; background-color: rgba(241, 241, 241, 0); color: #404040; font-size: 16px;">
            <div class="spacer" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px -5px 8px -15px; border: none; outline: none; background-color: #ddd; height: 1px;">&nbsp;</div>
            {card_data[2]}
            </div>
            """

        # 기본 지문
        else:
            card_html = '<div class="message general" style="font-family: Pretendard-Regular, sans-serif; padding: 0px 5px 6px 45px; margin: 0px; border: none; outline: none; position: relative; line-height: 1.25em; color: #3f3f3f; font-size: 16px;">'
            if not samespeaker:
                card_html += f"""
                <div class="spacer" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px -5px 8px -45px; border: none; outline: none; background-color: #e1e1e1; height: 1px;">&nbsp;</div>
                <div class="avatar" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; position: absolute; top: 0.2rem; left: 5px; width: 28px; height: 28px; align-items: stretch;" aria-hidden="true">
                    <img style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; width: 28px; height: 28px; object-fit: cover; border-radius: 0%;" src="REPLACEIMG" />
                </div>
                <span style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; font-weight: bold; position: relative; display: inline-block; left: -5px; vertical-align: top;" class="by">
                {card_data[1]}:</span>
                """
            card_html += f"{card_data[2]}</div>"

    # 귓말
    elif card_data[0] == "Whisper Card":
        card_html = '<div class="message private whisper" style="font-family: Pretendard-Regular, sans-serif; padding: 0px 5px 6px 45px; margin: 0px; border: none; outline: none; position: relative; line-height: 1.25em; background-color: #f2f5d3; color: #404040; font-size: 16px;">'
        if not samespeaker:
            card_html += f"""
            <div class="spacer" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px -5px 8px -45px; border: none; outline: none; background-color: #f0f092; height: 1px;">&nbsp;</div>
            <div class="avatar" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; position: absolute; top: 0.2rem; left: 5px; width: 28px; height: 28px; align-items: stretch;" aria-hidden="true">
                <img style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; width: 28px; height: 28px; object-fit: cover; border-radius: 0%;" src="REPLACEIMG" />
            </div>
            <span style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; font-weight: bold; position: relative; display: inline-block; left: -5px; vertical-align: top;" class="by">
            {card_data[1]}:</span>
            """
        card_html += f"{card_data[2]}</div>"
        
    card_html = insertportrait(card_data[1], card_html, portrait_path)
    card_html = card_html.replace("보리밥 PC", "드라로로")
    card_html = card_html.replace("미도 PC", "이그렌")
    card_html = card_html.replace("막가 PC", "룩")
    card_html = card_html.replace("베소 PC", "마샬")
    return card_html

# 기본 판정 카드 데이터
# ['Regular Roll Card', 'Speaker', 'Roll Title', -, ['roll', 'success'], -, -]
def regrollcard(card_item):
    card_data = ['Regular Roll Card']
    soup = BeautifulSoup(card_item, 'html.parser')

    speaker = soup.find('h4', class_='message-sender').get_text(strip=True)
    title = soup.find('span', class_='flavor-text')
    if title:
        title = title.get_text(strip=True)
        remove_words = {"기술", "판정", "굴림", "(근력)", "(민첩)", "(건강)", "(지능)", "(지혜)", "(매력)", "Skill", "Check", "Ability", "(Strength)", "(Dexterity)", "(Constitution)", "(Intelligence)", "(Wisdom)", "(Charisma)"}
        title = " ".join(word for word in title.split() if word not in remove_words)
    else:
        title = soup.find('div', class_='dice-formula')
    roll = soup.find('h4', class_= 'dice-total').get_text(strip=True)

    if title and isinstance(title, str):
        title = title.replace("캐릭터가 우선권을 굴립니다!", "우선권")
        title = title.replace("rolls for Initiative!", "우선권")

    card_data.append(speaker)
    card_data.append(title)
    card_data.append(None)
    card_data.append([roll, 'success'])
    if title and "죽음 내성" in title and int(roll)<10:
        card_data[4][1] = 'fail'

    return card_data

# Fill card_data for Midi Roll Cards
# ['Midi Roll Card', 'Speaker', 'Title', *'Description', *['attack roll', 'success/fail/crit/fumble'], *'Damage# + Damage#', *[('target', 'target AC#')...], *[Save DC, ('target', 'target saving throw#')...]
def midirollcard(card_item):
    card_data = ['Midi Roll Card']
    soup = BeautifulSoup(card_item, 'html.parser')

    # Speaker
    speaker_data = soup.find("h4", class_="message-sender")
    speaker = speaker_data.get_text(strip=True) if speaker_data else ""
    card_data.append(speaker)

    # Skill Name
    title_data = soup.find("span", class_="title")
    title = title_data.get_text(strip=True) if title_data else ""

    attack_roll_div = soup.find("div", class_="midi-qol-attack-roll")
    rollbonus = ""
    if attack_roll_div:
        center_text = attack_roll_div.find("div", style=lambda s: s and "text-align:center" in s)
        if center_text:
            rollbonus = center_text.get_text(strip=True)
    if rollbonus:
        title = title + " (" + rollbonus +")"

    card_data.append(title)

    # Description
    description_data = soup.find("div", class_="wrapper")
    description = ''.join(str(x) for x in description_data.contents) if description_data else ""
    description = description.strip('\n')
    card_data.append(description)

    # Attack Roll & Success / Fail
    success_pattern = r'<h4 class="dice-total success">(.*?)</h4>'
    fail_pattern = r'<h4 class="dice-total failure">(.*?)</h4>'
    crit_pattern = r'<h4 class="dice-total critical success">(.*?)</h4>'
    fumble_pattern = r'<h4 class="dice-total fumble failure">(.*?)</h4>'
    roll_pattern = [success_pattern, fail_pattern, crit_pattern, fumble_pattern]

    attack_div = soup.find("div", class_="midi-qol-attack-roll")
    if attack_div:
        for p in roll_pattern:
            match = re.search(p, str(attack_div))
            if match:
                attack_roll = match.group(1)
                if p == success_pattern:
                    extracted = [attack_roll, 'success']
                    break
                elif p == fail_pattern:
                    extracted = [attack_roll, 'fail']
                    break
                elif p == crit_pattern:
                    extracted = [attack_roll, 'crit']
                    break
                elif p == fumble_pattern:
                    extracted = [attack_roll, 'fumble']
                    break
            else:
                extracted = None
    else:
        extracted = None

    if extracted != None and extracted[0].isdigit():
        card_data.append(extracted)
    else:
        card_data.append(None)

    # Damage roll
    damage_roll_div = soup.find("div", class_="midi-qol-damage-roll")

    if damage_roll_div:
        totals = [h4.get_text(strip=True) for h4 in damage_roll_div.find_all("h4", class_="dice-total")]
        damage = " + ".join(totals)
        if damage != '':
             card_data.append(damage)
        else:
            card_data.append(None)
    else:
        card_data.append(None)
    
    # Hit target and target ac
    hits_display = soup.find("div", class_="midi-qol-hits-display")
    targets = []

    if hits_display:
        names = hits_display.find_all("div", class_="name-stacked")
        acs = hits_display.find_all("div", class_="midi-qol-ac")

        for name_div, ac_div in zip(names, acs):
            name = name_div.get_text(strip=True)
            ac = ac_div.get_text(strip = True)

            targets.append((name, ac))
        if len(targets) != 0:
            card_data.append(targets)
        else:
            card_data.append(None)
    else:
        card_data.append(None)

    # Targets and Saving throws
    saves_display = soup.find("div", class_="midi-qol-saves-display")
    save_results = []

    if saves_display:
        save_dc_target = saves_display.find("label", class_="midi-qol-saveDC")
        save_dc = save_dc_target.get_text(strip=True) if save_dc_target else ""
        if save_dc:
            save_results.append(save_dc)

        targets = saves_display.select("div.midi-qol.target")    
        for target in targets:
            name_tag = target.find("div", class_="midi-qol-gmTokenName")
            name = name_tag.get_text(strip=True) if name_tag else ""
            
            roll_tag = target.find("h4", class_="dice-total")
            roll = roll_tag.get_text(strip=True) if roll_tag else ""
            save_results.append((name,roll))
        if len(save_results) == 0:
            save_results = None
    else:
        save_results = None

    card_data.append(save_results)

    return card_data

# Fill card_data for Midi Roll Cards
# ['Midi Roll Card', 'Speaker', 'Title', *'Description', None, None, None, None]
def midiitemcard(card_item):
    card_data = ['Midi Roll Card']
    soup = BeautifulSoup(card_item, 'html.parser')

    # Speaker
    speaker_data = soup.find("h4", class_="message-sender")
    speaker = speaker_data.get_text(strip=True) if speaker_data else ""
    card_data.append(speaker)

    # Skill Name
    title_data = soup.find("h3", class_="item-name")
    title = title_data.get_text(strip=True) if title_data else ""
    card_data.append(title)

    # Description
    description_data = soup.find("div", class_="card-content")
    description = ''.join(str(x) for x in description_data.contents) if description_data else ""
    description = description.strip('\n')
    card_data.append(description)

    card_data.append(None)
    card_data.append(None)
    card_data.append(None)
    card_data.append(None)
    
    return card_data


def rollcard_reformat(card_data, previous_card, portrait_path):
    # Nonexist default state
    description_html = ''
    roll_html = ''
    damage_html = ''
    ac_html = ''
    save_html = ''
    # Error default state
    card_html = f"""
        <div class="message general you" style="font-family: Pretendard-Regular, sans-serif; padding: 5px 10px; margin: 5px 0; border-radius: 4px; background-color: #FFABAB; color: #000000; font-size: 16px; max-width: 200px; line-height: 1.25em;"> ERROR</div>"
        """
    samespeaker = False
    if previous_card[0] == card_data[0] and previous_card[1] == card_data[1]:
        samespeaker = True
    
    card_data += [None] * (8 - len(card_data))
    
    speaker = card_data[1]                          # str
    title = card_data[2]                            # str
    description = card_data[3]                      # str
    roll = card_data[4]                             # [attack roll, 'success'/'fail'/'crit'/'fumble']
    damage = card_data[5]    # str: damage# + damage# + ...
    ac = card_data[6]        # [(target, target AC),(target, target AC), ...]
    savedc = card_data[7]    # [Save DC, (target, target saving throw), (target, target saving throw), ...]
    
    if description:
        description_html = f'<div class="sheet-desc" style="font-family: Pretendard-Regular, sans-serif; padding: 5px 0px 2px; margin: 0px; border: none; outline: none; color: #b2b2b2; font-size: 11px;">{description}</div>'

    if roll:
        color = ''
        if card_data[4][1] == 'fail' or card_data[4][1] == 'fumble':
            color = 'color: #830101;'
        elif card_data[4][1] == 'crit':
            color = 'color: #3fb315;'
        roll_html = f'<div class="sheet-result" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none;"><span style="font-family: Fraunces, serif; padding: 2px 5px; margin: 0px; border: 0px; outline: none; background: transparent; font-weight: bold; cursor: help; font-size: 24px; text-align: center; {color}" class="inlinerollresult showtip tipsy-n-right">{card_data[4][0]}</span></div>'

    if damage:
        damage_text = f'<span style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: 0px; outline: none; background: transparent; font-weight: bold; cursor: help; text-align: center;" class="inlinerollresult showtip tipsy-n-right">{damage}</span>' + "</div>"
        damage_html = f'<div class="sheet-dmg" style="font-family: Pretendard-Regular, sans-serif; padding: 3px; margin: 2px 0px 0px; border: none; outline: none; font-size: 14px; background-color: #eeeeee;"> 피해:&nbsp;{damage_text}'

    if ac:
        ac_html = "&nbsp;".join([
        f'<span style="font-family: Pretendard-Regular, sans-serif; padding: 1px 5px; margin: 4px 0px 0px; border: none; outline: none; display: inline-block; background-color: #333333; border-radius: 2px; font-size: 11px; color: white;" class="sheet-tag">{target}{" AC: " + ac}</span>'
        for target, ac in card_data[6]])
    
    if savedc:
        temphtml1 = f'''<span style="font-family: Pretendard-Regular, sans-serif; padding: 1px 5px; margin: 4px 0px 0px; border: none; outline: none; display: inline-block; background-color: #333333; border-radius: 2px; font-size: 11px; color: white;" class="sheet-tag sheet-hl">{savedc[0]}</span>'''
        temphtml2 = ''.join([f'''&nbsp;<span style="font-family: Pretendard-Regular, sans-serif; padding: 1px 5px; margin: 4px 0px 0px; border: none; outline: none; display: inline-block; background-color: #dbdbdb; border-radius: 2px; font-size: 11px;" class="sheet-tag">{target}: 내성 굴림 {value}</span>''' for target, value in savedc[1:]])
        save_html = temphtml1 + temphtml2
        
    # total reformatted code``
    card_html = '<div class="message general" style="font-family: Pretendard-Regular, sans-serif; padding: 0px 5px 6px 45px; margin: 0px; border: none; outline: none; position: relative; line-height: 1.25em; color: #3f3f3f; font-size: 16px;">'
    if not samespeaker:
        card_html += f"""
        <div class="spacer" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px -5px 8px -45px; border: none; outline: none; background-color: #e1e1e1; height: 1px;">&nbsp;</div>
        <div class="avatar" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; position: absolute; top: 0.2rem; left: 5px; width: 28px; height: 28px; align-items: stretch;" aria-hidden="true">
            <img style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; width: 28px; height: 28px; object-fit: cover; border-radius: 0%;" src="REPLACEIMG" />
        </div>
        <span style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; font-weight: bold; position: relative; display: inline-block; left: -5px; vertical-align: top;" class="by">​{speaker}</span>
        """
    card_html += f"""
    <div class="sheet-rolltemplate-custom" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border-width: 10px 0px; border-image: initial; outline: none; position: relative; width: 100%; max-width: 500px; box-sizing: border-box; border-color: transparent initial transparent initial; border-style: solid initial solid initial;">
        <div class="sheet-rtw" style="font-family: Pretendard-Regular, sans-serif; padding: 12px; margin: 0px; border: none; outline: none; background-color: white; border-radius: 0px 20px;">
            <div class="sheet-rth" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none;">
                <span style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; display: block; font-size: 16px; font-weight: 800; line-height: 1.6;">{title}</span>
                {ac_html}
                {save_html}
            </div>
            <div class="sheet-rtb" style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 4px 0px 0px; border-top: 1px solid #dbdbdb; border-right: none; border-bottom: none; border-left: none; border-image: initial; outline: none;">
                {roll_html}
                {damage_html}
                {description_html}
            </div>
        </div>
    </div>
    """
    card_html +="</div>"

    card_html = insertportrait(speaker, card_html, portrait_path)
    card_html = card_html.replace("보리밥 PC", "드라로로")
    card_html = card_html.replace("미도 PC", "이그렌")
    card_html = card_html.replace("막가 PC", "룩")
    card_html = card_html.replace("베소 PC", "마샬")
    return card_html
    
# HTML에 포트레잇 추가
def insertportrait(speaker, card_html, portrait_path):
    portrait = "noimg"
    
    with open(portrait_path, 'r', encoding='utf-8') as file:
        lines = file.readlines()
        for line in lines:
            line = line.strip()
            if line.startswith(speaker + ":"):
                portrait = line.split(":", 1)[1].strip()
                break

    if portrait == "noimg":
        card_html = card_html.replace('<img style="font-family: Pretendard-Regular, sans-serif; padding: 0px; margin: 0px; border: none; outline: none; width: 28px; height: 28px; object-fit: cover; border-radius: 0%;" src="REPLACEIMG" />', '&nbsp;')
    else:
        card_html = card_html.replace("REPLACEIMG", portrait)

    return card_html

###########################################################################

# Start program

print("Starting program...")

while True:
    file_path = input("Enter full file path: ").strip('"')
    if not os.path.isfile(file_path):
        print("ERROR: File not found. Try again.")
        continue
    else:
        break

save_path = get_path("saved_path", "save path")

title = input("Enter title: ")

portrait_path = get_path("portraits", "path to portraits file", expect_file=True)

log = read_file(file_path) # Read file into str
content = parse_file(log) # Parse string into list

# Convert individual chat cards
temp = []
previous_card = ["No item"] # Previous card data

for card_item in content[:]:
    item_type = card_type(card_item)
    if item_type == "Damage Application Card":
        print("Damage Application Card: removed successfully.")
        continue  # Skip this card, do not append it to temp
    if item_type == "Duplicate Saving Throw Card":
        print("Duplicate Saving Throw Card removed successfully.")
        continue  # Skip this card, do not append it to temp
    if item_type == "Chat Card":
        card_data = chatcard(card_item)
        card_item = chatcard_reformat(card_data, previous_card, portrait_path)
        print("Chat Card: modified successfully.")
    if item_type == "Regular Roll Card":
        card_data = regrollcard(card_item)
        card_item = rollcard_reformat(card_data, previous_card, portrait_path)
        print("Regular Roll Card: modified successfully.")
    if item_type == "Midi Roll Card":
        card_data = midirollcard(card_item)
        card_item = rollcard_reformat(card_data, previous_card, portrait_path)
        print("Midi Roll Card: modified successfully.")
    if item_type == "Midi Item Card":
        card_data = midiitemcard(card_item)
        card_item = rollcard_reformat(card_data, previous_card, portrait_path)
        print("Midi Item Card: modified successfully")
    previous_card = card_data

    temp.append(card_item)  # Append the modified or kept card

new_log = "".join(temp) # Compile list into one string

# Create modified file
print("Creating the output file...")
create_file(save_path, new_log, title)

print("Exiting program.")
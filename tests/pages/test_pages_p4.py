import pytest

WORDS_12 = (
    "olympic term tissue route sense program under choose bean emerge velvet absurd"
)
WORDS_24 = "brush badge sing still venue panther kitchen please help panel bundle excess sign couch stove increase human once effort candy goat top tiny major"
WIDTH, HEIGHT = 320, 480


class Left(Exception):
    """Raised where a page waits for the user"""


@pytest.fixture
def page(mocker, p4_ws35):
    """A context for a page that stops where it waits, with the touch code
    that runs on the board"""
    import sys
    from krux.touch import Touch

    sys.modules["lcd"].string_has_wide_glyph.return_value = False
    ctx = mocker.MagicMock()
    ctx.input.wait_for_button.side_effect = Left
    ctx.input.wait_for_fastnav_button = ctx.input.wait_for_button
    ctx.input.buttons_active = False
    ctx.display.width.return_value = WIDTH
    ctx.display.height.return_value = HEIGHT
    touch = Touch.__new__(Touch)
    touch.width, touch.height = WIDTH, HEIGHT
    touch.clear_regions()
    ctx.input.touch = touch
    return ctx


def written(font=None):
    """The texts drawn in the new look, in order"""
    import sys

    calls = sys.modules["lcd"].text.call_args_list
    return [call.args[2] for call in calls if font is None or call.args[4] == font]


def lit_where_touched(touch):
    """Every light belongs to the place a touch on it selects"""
    count = 0
    for i, light in enumerate(touch.lights):
        if light:
            middle = ((light[0] + light[2]) // 2, (light[1] + light[3]) // 2)
            assert touch.valid_position(middle)
            assert touch.lights[touch._extract_index(middle)] == light, i
            count += 1
    return count


@pytest.mark.parametrize("mnemonic", [WORDS_12, WORDS_24])
def test_editor_shows_all_words_on_one_screen(page, mnemonic):
    from krux.pages.mnemonic_editor import MnemonicEditor

    with pytest.raises(Left):
        MnemonicEditor(page, mnemonic).edit()
    shown = written()
    assert [word for word in shown if word in mnemonic.split()] == mnemonic.split()
    assert "Esc" in shown and "Go" in shown
    assert lit_where_touched(page.input.touch) == 26


@pytest.mark.parametrize(
    "mnemonic, point, index",
    [
        (WORDS_12, (60, 45), 0),
        (WORDS_12, (300, 45), 0),
        (WORDS_12, (60, 390), 11),
        (WORDS_24, (60, 45), 0),
        (WORDS_24, (300, 45), 12),
        (WORDS_24, (300, 390), 23),
    ],
)
def test_editor_opens_the_touched_word(mocker, page, mnemonic, point, index):
    from krux.input import BUTTON_TOUCH
    from krux.pages.mnemonic_editor import MnemonicEditor

    page.input.wait_for_button.side_effect = [BUTTON_TOUCH]
    touch = page.input.touch
    mocker.patch.object(
        touch,
        "current_index",
        create=True,
        side_effect=lambda: touch._extract_index(point),
    )
    editor = MnemonicEditor(page, mnemonic)
    edit_word = mocker.patch.object(editor, "edit_word", side_effect=Left)
    with pytest.raises(Left):
        editor.edit()
    edit_word.assert_called_once_with(index)


def test_editor_greys_go_and_marks_the_last_word(page):
    import sys
    from krux import style_p4
    from krux.pages.mnemonic_editor import MnemonicEditor

    with pytest.raises(Left):
        MnemonicEditor(page, WORDS_12.replace("absurd", "zoo")).edit()
    inks = {call.args[2]: call.args[3] for call in sys.modules["lcd"].text.mock_calls}
    assert inks["zoo"] == style_p4.RED_TEXT
    assert inks["Go"] == style_p4.OFF


@pytest.mark.parametrize(
    "method, lights", [("enter_1248", 21), ("enter_1248_vertical", 18)]
)
def test_stackbit_entry_lights_what_is_touched(page, method, lights):
    from krux.pages.stack_1248 import Stackbit

    with pytest.raises(Left):
        getattr(Stackbit(page), method)()
    assert lit_where_touched(page.input.touch) == lights


def test_tiny_seed_entry_lights_what_is_touched(page):
    from krux.pages.tiny_seed import TinySeed

    with pytest.raises(Left):
        TinySeed(page).enter_tiny_seed()
    # 144 bits, and Esc and Go over half of the last row each
    touch = page.input.touch
    assert len([light for light in touch.lights[:144] if light]) == 144
    assert touch.lights[touch._extract_index((60, 450))] == touch.lights[144]
    assert touch.lights[touch._extract_index((260, 450))] == touch.lights[155]
    assert touch.lights[144] != touch.lights[155]


def test_plates_show_the_number_of_the_word(mocker, page):
    import sys
    from krux import pages_p4

    lcd = sys.modules["lcd"]
    # digits 2, 0, 4 and 8: one punch each, and none for the 0
    pages_p4.draw_plate(40, 60, 23, 24, 7, [2, 0, 4, 8])
    punched = [call.args for call in lcd.box.call_args_list[1:]]
    assert [((x - 40) // 23, (y - 60) // 24) for x, y, *_ in punched] == [
        (0, 1),
        (3, 1),
        (6, 1),
    ]


def test_tiny_seed_shows_the_bits_of_each_word(page):
    import sys
    from krux import pages_p4

    numbers = [2048, 1, 3] + [0] * 9
    pages_p4.draw_tiny_seed((29, 82, 23, 28), 13, numbers)
    dots = [call.args for call in sys.modules["lcd"].box.call_args_list[1:]]
    assert [((x - 29) // 23, (y - 82) // 28) for x, y, *_ in dots] == [
        (0, 0),
        (11, 1),
        (10, 2),
        (11, 2),
    ]
    assert "13" in written() and "24" in written()


@pytest.mark.parametrize(
    "rolls, entropy, poor, inks",
    [
        (0.5, 0.4, False, ("TEXT", "HIGHLIGHT")),
        (0.5, 0.4, True, ("TEXT", "RED_TEXT")),
        (1, 0.9, False, ("TEXT", "HIGHLIGHT")),
        (1.2, 1.1, False, ("CHARGE", "CHARGE")),
        (1.2, 1.1, True, ("CHARGE", "RED_TEXT")),
    ],
)
def test_dice_bars_turn_green_when_both_are_full(page, rolls, entropy, poor, inks):
    import sys
    from krux import pages_p4, style_p4

    pages_p4.draw_dice_progress(WIDTH, rolls, entropy, poor)
    fills = sys.modules["lcd"].fill_rectangle.call_args_list[1::2]
    assert [call.args[4] for call in fills] == [getattr(style_p4, ink) for ink in inks]
    assert all(call.args[2] <= WIDTH - 56 for call in fills)


def keys(count):
    from embit import bip39
    from embit.networks import NETWORKS
    from krux.key import Key, TYPE_MULTISIG

    return [
        Key(
            bip39.mnemonic_from_bytes(bytes([i]) * 16),
            TYPE_MULTISIG,
            NETWORKS["test"],
        )
        for i in range(count)
    ]


def load(page, ours, suffix="/<0;1>/*"):
    from krux.pages.home_pages.wallet_descriptor import WalletDescriptor
    from krux.wallet import Wallet

    page.wallet = Wallet(ours[0])
    ends = ["/<0;1>/*"] * (len(ours) - 1) + [suffix]
    expressions = [key.key_expression() + end for key, end in zip(ours, ends)]
    page.wallet.load("wsh(sortedmulti(2,%s))" % ",".join(expressions), 0)
    page.input.wait_for_button.side_effect = None
    WalletDescriptor(page).display_loading_wallet(page.wallet)


def test_loading_wallet_shows_whole_keys_above_the_question(page):
    import sys
    from krux.display import BOTTOM_PROMPT_LINE

    ours = keys(5)
    load(page, ours)
    # three keys, then a page with the other two
    assert page.input.wait_for_button.call_count == 1
    lcd = sys.modules["lcd"]
    assert lcd.box.call_count == 5
    for call in lcd.box.call_args_list:
        assert call.args[1] + call.args[3] <= BOTTOM_PROMPT_LINE
    shown = "".join(written())
    for key in ours:
        assert key.account_pubkey_str() in shown
        assert key.fingerprint_hex_str() in shown


def test_loading_wallet_warns_of_an_unusual_key_ending(page):
    import sys
    from krux import style_p4

    load(page, keys(2), "/7/<0;1>/*")
    reds = [
        call.args[2]
        for call in sys.modules["lcd"].text.call_args_list
        if call.args[3] == style_p4.RED_TEXT
    ]
    assert reds == ["/7/<0;1>/*"]


def test_a_key_card_never_hides_its_end(mocker, page):
    """An ending longer than the screen goes on on the next one, and the
    question waits for all of it"""
    import lcd
    from krux import pages_p4, style_p4
    from krux.pages.home_pages.wallet_descriptor import BOTTOM_PROMPT_LINE

    lines = ["line %d" % i for i in range(60)]
    key = mocker.MagicMock(suffix="/" + "1/" * 400, origin=None)
    mocker.patch.object(style_p4, "wrap", side_effect=[lines, ["xpub"]])
    card = pages_p4.KeyCard(page, "A", "unknown", key, style_p4.TEXT)
    seen = []
    while card.lines:
        lcd.text.reset_mock()
        assert card.draw(40, BOTTOM_PROMPT_LINE) <= BOTTOM_PROMPT_LINE
        shown = [c.args[2] for c in lcd.text.call_args_list]
        seen += [line for line in shown if line in lines + ["xpub"]]
    assert seen == lines + ["xpub"]


@pytest.mark.parametrize(
    "text, heading",
    [
        ("Wallet mismatch:", True),
        ("Passphrase (25):", True),
        ("P2WPKH > P2WSH", True),
        ("Region: A1", True),
        ("73c5da0a", False),
        ("m/84h", False),
        ("2026-12-12 10:00", False),
        ("bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu", False),
        ("₿ 0.1", False),
        ("bc1q cr8t e4kr 609g", False),
        (["Wallet"], False),
    ],
)
def test_only_plain_texts_are_headings(page, text, heading):
    from krux.style_p4 import is_heading

    assert is_heading(text) is heading


def test_data_is_handed_over_as_lines(mocker, page):
    from krux.display import Display
    from krux.pages import Page
    from krux.style_p4 import is_heading, is_message

    page.display.to_lines.side_effect = Display().to_lines
    lines = Page(page).as_data("correct horse")
    assert lines == ["correct horse"]
    assert not is_heading(lines) and not is_message(lines)


def test_data_stays_a_text_on_other_boards(mocker, amigo):
    from krux.pages import Page

    assert Page(mocker.MagicMock()).as_data("correct horse") == "correct horse"


def test_data_shows_what_would_look_like_something_else(page):
    """A character drawn as a plain space, a hyphen or nothing is not what
    the user would read it as"""
    from krux.display import Display
    from krux.pages import Page

    page.display.to_lines.side_effect = Display().to_lines
    for char in "\t\x00\r\x7f\xa0\xad\u2009\u200c\u202f\u2011\ue010\ufeff":
        assert Page(page).as_data("a" + char + "b") == ["a\ufffdb"]
    assert Page(page).as_data("a b-ç…₿\nд") == ["a b-ç…₿", "д"]


def test_scanned_address_is_drawn_in_one_font(mocker, page):
    """Parts of it are drawn once more in color, at the places the letters
    have in Krux's own font"""
    from krux.display import Display
    from krux.format import format_address
    from krux.pages.qr_view import SeedQRView
    from krux.style_p4 import is_heading

    address = "bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu"
    page.display.to_lines.side_effect = Display().to_lines
    colored = mocker.MagicMock()
    view = SeedQRView(page, data=address, title=format_address(address))
    mocker.patch.object(view, "draw_grided_qr")
    page.input.wait_for_button.side_effect = [0]
    view.display_qr(transcript_tools=False, quick_exit=True, highlight_function=colored)
    drawn = page.display.draw_hcentered_text.call_args.args[0]
    assert isinstance(drawn, list)
    assert "".join(drawn).replace("\u2009", "").replace(" ", "") == address
    assert colored.call_args.args[0] == format_address(address)
    assert not is_heading(format_address(address))


@pytest.mark.parametrize("mounted", [True, False])
def test_says_when_the_storage_could_not_be_read(mocker, page, mounted):
    import sys
    from krux.pages_p4 import storage_note

    mocker.patch.dict(sys.modules, flash=mocker.MagicMock(mounted=mounted))
    page.input.wait_for_button.side_effect = None
    storage_note(page)
    assert page.display.draw_centered_text.called is not mounted
    assert page.input.wait_for_button.called is not mounted


def test_storing_a_mnemonic_goes_on_without_a_touch(mocker, page):
    from krux.pages import encryption_ui

    mocker.patch("krux.encryption.MnemonicStorage").return_value = mocker.MagicMock(
        list_mnemonics=lambda sd_card: [],
        store_encrypted_kef=lambda *args: True,
    )
    menu = encryption_ui.EncryptMnemonic(page)
    menu._encrypt_mnemonic_with_label = lambda: (b"sealed", "73c5da0a")
    page.input.wait_for_button.side_effect = None
    menu.store_mnemonic_on_memory()
    page.input.wait_for_button.assert_called_once_with(
        False, encryption_ui.STORED_MSG_TIME
    )


TXID = "963a4efb4b74cf43965b74a2ec8eb7e023778c043cf69a7cd47cf7bb0267b14f"


def signer_of(mocker, script_type, amount):
    txid = bytes.fromhex(TXID)
    signer = mocker.MagicMock(policy={"type": script_type}, spend_amount=amount)
    signer.psbt.tx.txid.return_value = txid
    return signer


@pytest.mark.parametrize("script_type", ["p2wpkh", "p2wsh", "p2tr"])
def test_signed_page_shows_the_amount_and_the_id(mocker, page, script_type):
    import sys
    from krux import pages_p4

    lcd = sys.modules["lcd"]
    lcd.draw_string.reset_mock()
    lcd.text.reset_mock()
    with pytest.raises(Left):
        pages_p4.signed_page(page, signer_of(mocker, script_type, 60000))
    texts = written()
    assert "Signed" in texts and "Transaction ID" in texts
    assert "₿\u20090.00\u2009060\u2009000" in texts
    groups = [call.args[2] for call in lcd.draw_string.call_args_list][-16:]
    assert "".join(groups) == TXID


@pytest.mark.parametrize("script_type", ["p2pkh", "p2sh", "p2sh-p2wpkh", "p2sh-p2wsh"])
def test_signed_page_leaves_out_an_id_that_is_not_final(mocker, page, script_type):
    import sys
    from krux import pages_p4

    sys.modules["lcd"].text.reset_mock()
    with pytest.raises(Left):
        pages_p4.signed_page(page, signer_of(mocker, script_type, 0))
    texts = written()
    assert "Signed" in texts and "Transaction ID" not in texts
    assert not [text for text in texts if "₿" in text]


def test_signed_message_does_not_wait(page):
    from krux import pages_p4

    pages_p4.signed_page(page)
    page.input.wait_for_button.assert_not_called()


def spending(key, nested):
    """A transaction that spends one output of the key's first address"""
    from embit import script
    from embit.psbt import PSBT, DerivationPath
    from embit.transaction import Transaction, TransactionInput, TransactionOutput

    pub = key.root.derive(key.derivation + "/0/0").get_public_key()
    program = script.p2wpkh(pub)
    owned = script.p2sh(program) if nested else program
    vin = [TransactionInput(b"\x11" * 32, 0)]
    away = script.Script(b"\x00\x14" + b"\x22" * 20)
    psbt = PSBT(Transaction(vin=vin, vout=[TransactionOutput(60000, away)]))
    psbt.inputs[0].witness_utxo = TransactionOutput(61000, owned)
    if nested:
        psbt.inputs[0].redeem_script = program
    path = [index + 2**31 for index in (49 if nested else 84, 0, 0)] + [0, 0]
    psbt.inputs[0].bip32_derivations[pub] = DerivationPath(key.fingerprint, path)
    return psbt


def test_the_id_shown_is_that_of_the_finished_transaction(mocker, p4_ws35):
    """A real signature: what the page shows before the transaction is put
    together is the ID it has afterwards"""
    from embit.finalizer import finalize_psbt
    from embit.networks import NETWORKS
    from krux.key import Key, TYPE_SINGLESIG, P2WPKH, P2SH_P2WPKH
    from krux.pages_p4 import final_txid
    from krux.psbt import PSBTSigner
    from krux.qr import FORMAT_NONE
    from krux.wallet import Wallet

    words = "abandon " * 11 + "about"
    for script_type in (P2WPKH, P2SH_P2WPKH):
        key = Key(words, TYPE_SINGLESIG, NETWORKS["main"], script_type=script_type)
        psbt = spending(key, script_type != P2WPKH)
        signer = PSBTSigner(Wallet(key), psbt.serialize(), FORMAT_NONE)
        signer.outputs()
        signer.sign()
        final = finalize_psbt(signer.psbt).txid()
        assert signer.spend_amount == 60000
        if script_type == P2WPKH:
            assert final_txid(signer) == final
        else:
            # it changed, which is why it is not shown
            assert final_txid(signer) is None
            assert signer.psbt.tx.txid() != final


@pytest.fixture
def back(mocker, page):
    """Every menu is left by its way back, which it has to have"""
    from krux.pages import Menu

    def run_loop(menu, *_args, **_kwargs):
        assert menu.look.has_back
        return menu.back_index, menu.menu[menu.back_index][1]()

    mocker.patch.object(Menu, "run_loop", run_loop)
    return page


def test_there_is_a_way_back_from_the_key_of_an_encryption(back):
    from krux.pages.encryption_ui import EncryptionKey

    assert EncryptionKey(back).encryption_key(creating=True) is None


def test_there_is_a_way_back_from_how_to_encrypt(mocker, back):
    from krux.pages.encryption_ui import KEFEnvelope

    envelope = KEFEnvelope(back)
    mocker.patch.object(envelope, "prompt", return_value=False)
    before = envelope.mode, envelope.version
    assert envelope.input_mode_ui() is None
    assert envelope.input_version_ui() is None
    assert (envelope.mode, envelope.version) == before


def test_there_is_a_way_back_from_a_qr_image(back):
    from krux.pages import MENU_CONTINUE
    from krux.pages.qr_view import SeedQRView

    view = SeedQRView(back, data="0" * 48, title="73c5da0a")
    assert view.save_qr_image_menu() == MENU_CONTINUE


def test_going_back_from_the_dice_is_asked_about_first(mocker, page):
    from krux.pages.new_mnemonic.dice_rolls import DiceEntropy

    dice = DiceEntropy(page)
    mocker.patch.object(dice, "_rolls_menu", side_effect=[2, 2])
    prompt = mocker.patch.object(dice, "prompt", side_effect=[True, False, True])
    mocker.patch.object(dice, "choose_len_mnemonic", return_value=12)
    mocker.patch.object(dice, "calculate_entropy", return_value=999)
    mocker.patch.object(dice, "pattern_detection", return_value=False)
    mocker.patch.object(dice, "capture_from_keypad", return_value="")
    dice.rolls = ["1"] * 50
    assert dice.new_key() is None
    assert prompt.call_count == 3


@pytest.mark.parametrize(
    "method, title",
    [
        ("_coin_type", "Network"),
        ("_policy_type", "Policy Type"),
        ("_script_type", "Script Type"),
        ("_script_type_multisig", "Script Type"),
        ("_miniscript_type", "Script Type"),
    ],
)
def test_the_wallet_choices_are_headed_by_what_they_choose(mocker, back, method, title):
    from krux import style_p4
    from krux.pages import Menu
    from krux.pages.wallet_settings import WalletSettings

    mocker.patch.object(style_p4, "titles", ["From Storage"])
    seen = []
    run_loop = Menu.run_loop

    def look_at(menu, *args, **kwargs):
        seen.append(menu.look.title)
        return run_loop(menu, *args, **kwargs)

    mocker.patch.object(Menu, "run_loop", look_at)
    getattr(WalletSettings(back), method)()
    assert seen == [title]


def touching(ctx, points):
    """Answers each wait with the next point, as the touch code would. A
    point that belongs to nothing leaves the page waiting."""
    from krux.input import BUTTON_TOUCH

    points = list(points)

    def wait(*_args, **_kwargs):
        while points:
            point = points.pop(0)
            if ctx.input.touch.valid_position(point):
                ctx.input.touch.state = 0
                ctx.input.touch._store_points(point)
                return BUTTON_TOUCH
        raise Left

    ctx.input.wait_for_button.side_effect = wait


def wallet_key():
    from embit.networks import NETWORKS
    from krux.key import Key, TYPE_SINGLESIG

    return Key(WORDS_12, TYPE_SINGLESIG, NETWORKS["main"])


NO, YES = (80, 440), (240, 440)


def test_only_yes_signs_a_message(mocker, page):
    """Whoever wrote the message cannot get it signed by a touch on No, on
    the message, or between the two"""
    from krux.pages.home_pages.sign_message_ui import SignMessage

    path = "m/84h/0h/0h/0/0"
    page.wallet.key = wallet_key()
    page.display.draw_hcentered_text.return_value = 1
    page.display.to_lines.side_effect = lambda text, *_: [text]
    signs = mocker.spy(page.wallet.key, "sign_at")
    ui = SignMessage(page)
    mocker.patch.object(ui, "fit_to_line", return_value="bc1q")

    touching(page, [NO])
    assert ui._sign_at_address(b"pay me", path, "bc1q") is None
    # also the edge of the screen beside Yes, below it and the gap between
    touching(
        page,
        [(80, 100), (240, 100), (240, 400), (317, 440), (240, 478), (160, 440)],
    )
    with pytest.raises(Left):
        ui._sign_at_address(b"pay me", path, "bc1q")
    signs.assert_not_called()

    # the touch after it leaves the page with the signature
    touching(page, [YES, YES])
    assert ui._sign_at_address(b"pay me", path, "bc1q")
    signs.assert_called_once()


def test_only_its_entry_signs_a_transaction(mocker, page):
    """The arrow, the heading and the entry of a missing card sign nothing"""
    from krux.pages.home_pages.home import Home
    from krux.psbt import PSBTSigner
    from krux.qr import FORMAT_NONE
    from krux.wallet import Wallet

    key = wallet_key()
    page.wallet = Wallet(key)
    page.is_logged_in.return_value = True
    psbt = spending(key, nested=False).serialize()
    signer = PSBTSigner(page.wallet, psbt, FORMAT_NONE)
    signer.outputs()
    signs = mocker.spy(signer, "sign")
    home = Home(page)
    mocker.patch.object(home, "has_sd_card", return_value=False)

    def entry(index):
        """The middle of an entry of the menu on the screen"""
        x0, y0, x1, y1 = page.input.touch.rects[index]
        return ((x0 + x1) // 2, (y0 + y1) // 2)

    touching(page, [(200, 10)])
    with pytest.raises(Left):
        home._sign_menu(signer, None, [])
    to_qr, to_sd, arrow = entry(1), entry(2), entry(3)

    touching(page, [(200, 50), to_sd])
    with pytest.raises(Left):
        home._sign_menu(signer, None, [])
    touching(page, [arrow])
    home._sign_menu(signer, None, [])
    signs.assert_not_called()
    assert not signer.psbt.inputs[0].partial_sigs

    touching(page, [to_qr])
    with pytest.raises(Left):
        home._sign_menu(signer, None, [])
    assert signer.psbt.inputs[0].partial_sigs

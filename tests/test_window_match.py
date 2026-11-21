"""Which window counts as 'the game'. A Discord channel called #roblox must not."""
from finish_the_word.winutil import pick_window, rank_window

WANT = "Roblox"


def w(hwnd, title, exe):
    return (hwnd, title, exe, hwnd)


def test_discord_window_with_roblox_in_its_title_is_never_the_game():
    assert rank_window("#roblox | My Server - Discord", "Discord.exe", WANT) is None
    assert rank_window("roblox trading - Discord", "DiscordPTB.exe", WANT) is None


def test_terminals_editors_and_explorer_are_skipped_too():
    for exe in ("cmd.exe", "WindowsTerminal.exe", "powershell.exe", "Code.exe",
                "explorer.exe", "python.exe", "notepad.exe", "Slack.exe", "Spotify.exe"):
        assert rank_window(r"C:\games\Roblox bot", exe, WANT) is None, exe


def test_roblox_player_process_beats_everything():
    assert rank_window("Roblox", "RobloxPlayerBeta.exe", WANT) == 0
    assert rank_window("Some Game - Roblox", "RobloxPlayerBeta.exe", WANT) == 0
    # Studio is not the game
    assert rank_window("Roblox Studio", "RobloxStudioBeta.exe", WANT) == 2


def test_exact_title_and_browser_tab_still_work():
    assert rank_window("Roblox", "Windows10Universal.exe", WANT) == 1      # Microsoft Store app
    assert rank_window("Roblox - Google Chrome", "chrome.exe", WANT) == 2  # playing in a browser
    assert rank_window("Notes", "chrome.exe", WANT) is None


def test_untitled_and_empty_never_match():
    assert rank_window("", "RobloxPlayerBeta.exe", WANT) is None
    assert rank_window("Roblox", "RobloxPlayerBeta.exe", "") is None


def test_custom_window_title_is_not_hijacked_by_the_roblox_process():
    assert rank_window("Roblox", "RobloxPlayerBeta.exe", "Some Browser Game") is None
    assert rank_window("Some Browser Game - Chrome", "chrome.exe", "Some Browser Game") == 2


def test_pick_window_prefers_the_game_over_discord_whatever_the_order():
    discord = w(1, "#roblox - Discord", "Discord.exe")
    chrome = w(2, "Roblox wiki - Google Chrome", "chrome.exe")
    game = w(3, "Roblox", "RobloxPlayerBeta.exe")
    for order in ([discord, chrome, game], [game, chrome, discord], [chrome, discord, game]):
        assert pick_window(order, WANT) == 3
    assert pick_window([discord], WANT) is None            # only Discord open: don't touch it
    assert pick_window([discord, chrome], WANT) == 2


def test_equal_ranks_go_to_the_topmost_window():
    a = w(10, "Roblox - Google Chrome", "chrome.exe")
    b = w(11, "Roblox - Google Chrome", "chrome.exe")
    assert pick_window([a, b], WANT) == 10 and pick_window([b, a], WANT) == 11

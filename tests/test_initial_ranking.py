import pytest
from conftest import base_run_before_tests

from ranking_table_tennis import helpers, preprocess, preprocess_unattended
from ranking_table_tennis.configs import ConfigManager


@pytest.mark.parametrize("unattended", [False, True])
def test_record_first_tournament_for_new_initial_entry(tmp_path, monkeypatch, unattended):
    monkeypatch.chdir(tmp_path)
    base_run_before_tests()
    ConfigManager().set_current_config(date="220101")
    initial_tid = ConfigManager().current_config.initial_metadata.initial_tid
    players = helpers.load_players_sheet()
    tournaments = helpers.load_tournaments_sheets()
    first_tid = next(iter(tournaments))
    pid = players.get_pid(tournaments.get_players_names(first_tid)[0])

    # Start from a legacy sheet with one known player missing a rating.
    rankings = helpers.load_initial_ranking_sheet()
    rankings.ranking_df = rankings.ranking_df.loc[rankings.ranking_df.pid != pid]
    helpers.save_ranking_sheet(initial_tid, tournaments, rankings, players)

    if unattended:
        monkeypatch.setattr(helpers, "no_updates_stop_workflow", lambda *_: None)
        monkeypatch.setattr(helpers.excel, "upload_sheet_from_df", lambda *a, **kw: None)
        preprocess_unattended.main(download=False)
    else:
        answers = iter(["1200", ""])
        monkeypatch.setattr("builtins.input", lambda _: next(answers))
        preprocess.main(offline=True)

    loaded = helpers.load_initial_ranking_sheet()
    assert loaded[initial_tid, pid, "added_tid"] == first_tid
    assert loaded.ranking_df.added_tid.count() == 1
    helpers.save_ranking_sheet(initial_tid, tournaments, loaded, players)
    assert helpers.load_initial_ranking_sheet()[initial_tid, pid, "added_tid"] == first_tid

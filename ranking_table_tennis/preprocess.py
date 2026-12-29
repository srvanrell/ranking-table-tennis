import logging
from urllib import request

from ranking_table_tennis import helpers
from ranking_table_tennis.configs import ConfigManager

logger = logging.getLogger(__name__)


def main(offline=True, assume_yes=False, config_initial_date="220101"):
    """Preprocess matches on xlsx tournaments database.

    Function to run before compute_rankings.main().
    It will use xlsx tournaments database and config.yaml.
    It will output xlsx tournaments database updated.
    It will save players and tournaments in pickles.

    It looks for unknown or unrated players.
    It will ask for information not given and saves the result into the same xlsx

    If offline=True it will execute preprocessing locally (not retrieving or uploading updates).
    """
    logger.info("Starting preprocess!")

    ConfigManager().set_current_config(date=config_initial_date)
    cfg = ConfigManager().current_config

    xlsx_file = cfg.io.data_folder + cfg.io.xlsx.tournaments_filename

    if not offline:
        if assume_yes:
            retrieve = "yes"
        else:
            retrieve = input("\nDo you want to retrieve online sheet [Y/n]? ")

        if retrieve.lower() != "n":
            logger.info("Downloading and saving '%s'", xlsx_file)
            request.urlretrieve(cfg.io.tournaments_gdrive, xlsx_file)

    # Loading all tournament data
    tournaments = helpers.load_tournaments_sheets()

    # Loading players list
    players = helpers.load_players_sheet()

    # Assign pid to known players
    tournaments.assign_pid_from_players(players)

    # Loading initial ranking
    rankings = helpers.load_initial_ranking_sheet()
    initial_tid = cfg.initial_metadata.initial_tid

    # Loading temp ranking and players. It will be deleted after a successful preprocessing
    players_temp, ranking_temp = helpers.load_temp_players_ranking()

    # unknown_player_should_update = False

    for tid in tournaments:
        logger.info("** Processing %s", tid)

        for name in tournaments.get_players_names(tid):
            unknown_player = False
            if players.get_pid(name) is None:
                # unknown_player_should_update = True
                if players_temp.get_pid(name) is None:
                    unknown_player = True
                    association = input(f"\nEnter the affiliation of {name}: (optional field)\n")
                    city = input(f"\nEnter the city of {name}: (optional field)\n")
                    # Assign a pid for the new given player and add it to the list
                    players.add_new_player(name, association, city)
                    # Save a temp player to resume preprocessing, if necessary
                    players_temp.add_player(players[players.get_pid(name)])
                else:
                    logger.info("~~ UNCOMPLETE preprocessing detected. Resuming...")
                    players.add_player(players_temp[players_temp.get_pid(name)])
                logger.info(f"\n{players[players.get_pid(name)]}\n")

            pid = players.get_pid(name)

            # Category will be asigned
            if rankings[initial_tid, pid] is None:
                # unknown_player_should_update = True
                if ranking_temp[initial_tid, pid] is None:
                    unknown_player = True

                    # Will print available ratings of known players
                    helpers.suggest_initial_rating(tournaments, players, rankings, name, tid)

                    text_to_show = f"\nEnter the initial rating points for {name}"
                    text_to_show += " (category will be auto-assigned):\n"
                    initial_rating = int(input(text_to_show))
                    rankings.add_new_entry(initial_tid, pid, initial_rating, added_tid=tid)
                    # Save a temp ranking of the player to resume preprocessing, if necessary
                    ranking_temp.add_entry(rankings[initial_tid, pid])
                else:
                    logger.info("~~ UNCOMPLETE preprocessing detected. Resuming...")
                    rankings.add_entry(ranking_temp[initial_tid, pid])

                logger.info(
                    f"\n{rankings[initial_tid, pid][['tid', 'pid', 'rating', 'category']]}\n"
                    f"{players[pid]['name']}"
                )
            elif rankings[initial_tid, pid, "rating"] < 0:
                # unknown_player_should_update = True
                # Will print available ratings of known players
                helpers.suggest_initial_rating(tournaments, players, rankings, name, tid)

                text_to_show = f"\nEnter the initial rating points for {name}"
                text_to_show += " (category will be auto-assigned):\n"
                initial_rating = int(input(text_to_show))
                rankings[initial_tid, pid, "rating"] = initial_rating

            if unknown_player:
                retrieve = input(
                    "press Enter to continue or Kill this process to forget last player data\n"
                )
                helpers.save_temp_players_ranking(players_temp, ranking_temp)

        # FIXME Update config but do not affect initial tid
        # tournament_date = tournaments[tid].iloc[0].date.strftime("%y%m%d")
        # ConfigManager().set_current_config(date=tournament_date)
        # rankings.update_config()

    # Update the online version
    upload = False
    if not offline and not assume_yes:
        answer = input("\nDo you want to update online sheets [Y/n]? ")
        upload = answer.lower() != "n"
    elif not offline and assume_yes:
        upload = True

    # Update the online version if an unknown player was found during preprocessing
    # disable unknown player detection impidding sheet automatic sorting and fixing
    # upload = upload and unknown_player_should_update

    # Saving complete list of players, including new ones
    helpers.save_players_sheet(players, upload=upload)

    # Saving initial rankings for all known players
    rankings.update_categories(initial_tid)
    helpers.save_ranking_sheet(initial_tid, tournaments, rankings, players, upload=upload)

    # Remove temp files after a successful preprocessing
    helpers.remove_temp_players_ranking()

    helpers.save_to_pickle(players=players, tournaments=tournaments)

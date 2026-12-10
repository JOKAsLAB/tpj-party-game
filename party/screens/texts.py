"""The words the screens show the player, in Portuguese: titles, messages and hints, in one place.
The options of each menu are written where the menu is made."""

from party.core.state import MinigameId

GAME_TITLE: str = "PARTY GAME"
CODE_NOTICE: str = "Tinta {} desbloqueada"  # under the main menu, with the code that was typed
MINIGAME_NAMES: dict[MinigameId, str] = {
    MinigameId.HOCKEY: "Hóquei", MinigameId.PAINT: "Pinta a arena", MinigameId.PETANQUE: "Petanca",
}
HOST_TITLE: str = "CRIAR SALA"
FIND_TITLE: str = "PROCURAR SALA"
WAITING: str = "À espera de outro jogador…"
SEARCHING: str = "À procura de salas…"
NO_NETWORK: tuple[str, ...] = ("Sem rede.", "Liga o Wi-Fi e volta a entrar.")
ROOM_TAKEN: tuple[str, ...] = ("Este PC já tem uma sala.", "Fecha o outro jogo e volta.")
JOIN_TITLE: str = "A ENTRAR"
JOINING: str = "A ligar à sala…"
JOIN_FAILED: tuple[str, ...] = ("Não deu para entrar.", "A sala fechou ou está cheia.")
LOBBY_TITLE: str = "SALA"
YOU_WAITING: str = "Tu: Enter para começar"
YOU_READY: str = "Tu: a postos"
OTHER_WAITING: str = "Outro jogador: a decidir"
OTHER_READY: str = "Outro jogador: a postos"
OTHER_LEFT: str = "O outro jogador saiu."
CONNECTION_LOST: str = "A ligação caiu."
BACK_HINT: str = "Esc: voltar"  # on the screens with no options, where nothing else says how to leave
LOBBY_HINT: str = "Esc: sair da sala"
ROOM_MENU_TITLE: str = "A PARTIDA CONTINUA"  # not "PAUSA": a room's match never stops (ADR 0031)
LEAVE_ROOM: str = "Sair da sala"
ROOM_END_OPTIONS: tuple[str, ...] = ("Revanche", LEAVE_ROOM)  # at the end of a room's match, before this yes

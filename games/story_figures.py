"""Décors individuels utilisés dans les templates Django."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Figure:
    artwork: str
    letter: str
    location: str
    period: float
    delay: float


FIGURES = {
    "archives": Figure("elf_12.svg", "L", "Archives · sur la tranche d’un dossier", 7.3, -4.0),
    "chimney": Figure("elf_01.svg", "T", "Maison · près de la cheminée", 6.6, -2.4),
    "dormer": Figure("elf_02.svg", "O", "Maison · derrière la lucarne", 8.4, -1.9),
    "fir": Figure("elf_03.svg", "N", "Maison · derrière le sapin", 7.1, -4.7),
    "garland": Figure("elf_05.svg", "R", "Maison · au-dessus de la guirlande", 5.9, -2.1),
    "gifts": Figure("elf_04.svg", "K", "Maison · parmi les cadeaux", 8.7, -3.7),
    "login": Figure("elf_06.svg", "A", "Connexion · contre le papier d’invitation", 7.8, -3.2),
    "puzzle": Figure("elf_08.svg", "J", "Énigmes · en marge de la consigne", 8.1, -4.2),
    "ranking": Figure("elf_09.svg", "N", "Classement · près du tableau d’honneur", 6.3, -1.4),
    "register": Figure("elf_07.svg", "T", "Inscription · près du monogramme", 7.5, -2.8),
    "shop": Figure("elf_10.svg", "U", "Boutique · près de la vitrine", 9.1, -5.4),
    "terms": Figure("elf_13.svg", "I", "CGU · à côté de la signature", 9.4, -4.8),
    "trophies": Figure("elf_11.svg", "O", "Trophées · près de la galerie", 6.9, -3.4),
}

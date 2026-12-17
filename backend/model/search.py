# pylint: disable=invalid-name

from pydantic import BaseModel


class SearchModel(BaseModel, extra="ignore"):
    species: list[str] | None = None
    origin: list[str] | None = None
    organType: list[str] | None = None
    cellType: list[str] | None = None
    brainRegion: list[str] | None = None
    protocolNames: list[str] | None = None
    keywords: list[str] | None = None
    experimenter: list[str] | None = None
    lab: list[str] | None = None
    date_from: str | None = None
    date_to: str | None = None
    experimentName: str | None = None
    control: list[str] | None = None
    sham: list[str] | None = None
    pharmacology: list[str] | None = None
    radiation: list[str] | None = None
    stimulus: list[str] | None = None
    disease: list[str] | None = None
    deviceMEA: list[str] | None = None
    chipTypeMEA: list[str] | None = None
    deviceMicroscope: list[str] | None = None
    taskMicroscope: list[str] | None = None

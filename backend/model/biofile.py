# pylint: disable=invalid-name
# pylint: disable=missing-class-docstring
"""
This module contains the data models used in the CellRex backend.

The data models define the structure and validation rules for various
entities used in the application. Each data model is defined as a Pydantic
BaseModel subclass, with optional fields and validation logic.
"""

from pydantic import BaseModel, Field, field_validator, model_validator


class Control(BaseModel):
    name: str = ...
    wells: list[str] | None = None


class Sham(BaseModel):
    name: str = ...
    wells: list[str] | None = None
    notes: str | None = None


class Pharmacology(BaseModel):
    name: str = ...
    concentration: float | None = None
    concentrationUnit: str | None = None
    exposure: float | None = None
    exposureUnit: str | None = None
    wells: list[str] | None = None
    notes: str | None = None


class Radiation(BaseModel):
    name: str = ...
    dosage: float | None = None
    dosageUnit: str | None = None
    exposure: float | None = None
    exposureUnit: str | None = None
    irradiationDevice: str | None = None
    wells: list[str] | None = None
    notes: str | None = None


class Stimulus(BaseModel):
    name: str = ...


class Disease(BaseModel):
    name: str = ...
    wells: list[str] | None = None
    notes: str | None = None


class InfluenceGroup(BaseModel):
    control: Control | None = None
    sham: Sham | None = None
    pharmacology: Pharmacology | None = None
    radiation: Radiation | None = None
    stimulus: Stimulus | None = None
    disease: Disease | None = None


class AntibodyGroup(BaseModel):
    prim: str | None = None
    sec: str | None = None


class IFStaining(BaseModel):
    numAntibodies: int | None = Field(..., ge=0)
    antibodyGroups: dict[str, AntibodyGroup] = ...
    abCon: str | None = None
    dyeOth: str | None = None


class Ca2Imaging(BaseModel):
    dye: str | None = None


class Microscope(BaseModel):
    type: str = ...
    name: str = ...
    magnification: list | None = None
    task: str = ...
    ifStaining: IFStaining | None = None
    ca2Imaging: Ca2Imaging | None = None
    brightfield: dict | None = None

    @model_validator(mode="after")
    def check_exactly_one(self):
        if [self.ifStaining, self.ca2Imaging, self.brightfield].count(None) != 2:
            raise ValueError(
                "Exactly one of ifStaining, ca2Imaging, or brightfield must be provided"
            )
        return self


class MEA(BaseModel):
    name: str = None
    chipType: str = None
    chipId: int | None = None
    recDur: int | None = None
    rate: int | None = None


class LabDevice(BaseModel):
    microscope: Microscope | None = None
    mea: MEA | None = None

    @model_validator(mode="after")
    def check_microscope_or_mea(self):
        microscope, mea = self.microscope, self.mea
        if (microscope is None and mea is None) or (
            microscope is not None and mea is not None
        ):
            raise ValueError("Exactly one of microscope or mea must be provided")
        return self


class Protocol(BaseModel):
    name: str = ...
    path: str = ...
    notes: str | None = None
    text: str = ...


class Filecontext(BaseModel, extra="forbid"):
    species: str = ...
    origin: str = ...
    organType: str = ...
    cellType: str = ...
    brainRegion: list[str] = None
    protocolNames: list[str] | None = None
    cellID: str | None = None
    protocols: dict[str, Protocol] | None = None
    keywords: list[str] = Field(..., min_length=1)
    experimenter: list[str] = Field(..., min_length=1)
    lab: list[str] = Field(..., min_length=1)
    date: str = ...
    time: str | None = None
    experimentName: str = ...
    precursorExperimentNames: list[str] | None = None
    sampleID: int = ...
    ageDIV: int | None = None
    ageDAP: int | None = None
    numInfluenceGroups: int = Field(..., gt=0)
    influenceGroups: dict[str, InfluenceGroup] = ...
    labDeviceType: str = ...
    labDevice: LabDevice = ...
    notes: str | None = None
    smiley: int | None = None
    creationDate: str = ...
    filepath: str = ...

    @field_validator("influenceGroups")
    @classmethod
    def must_contain_at_least_one_item(cls, v):
        if not v:
            raise ValueError("influenceGroups must contain at least one item")
        return v

    @model_validator(mode="after")
    def check_age(self):
        ageDIV = self.ageDIV
        ageDAP = self.ageDAP
        if ageDIV is None and ageDAP is None:
            raise ValueError("Either ageDIV or ageDAP must be provided")
        return self


class Biofile(BaseModel, extra="forbid"):
    filecontext: Filecontext = None
    filepath: str = None
    filesize: int = None
    filehash: str = None
    filetype: str = None


class FilecontextOptional(BaseModel):
    species: str | None = None
    origin: str | None = None
    organType: str | None = None
    cellType: str | None = None
    brainRegion: list[str] | None = None
    experimentName: str | None = None
    sampleID: int | None = None
    ageDIV: int | None = None
    ageDAP: int | None = None
    influenceGroups: dict[str, InfluenceGroup] | None = None
    labDevice: LabDevice | None = None

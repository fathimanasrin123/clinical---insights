from dataclasses import asdict, dataclass, replace

from app.core.config import settings
from app.ml.mura_inference import MODEL_ID as MURA_MODEL_ID, SUPPORTED_BODY_PARTS
from app.models.entities import BodyPart


PAN_ANATOMY_MODEL_ID = "VictorButoi/flexray"
PAN_ANATOMY_MODEL_REVISION = "6b63ddf09cfdff99aea494e3738cf243a4e22cdb"


@dataclass(frozen=True)
class ModelCapability:
    body_part: BodyPart
    display_name: str
    validation_model: str
    pathology_model: str | None = None
    analysis_available: bool = False
    task: str = "Anatomy validation and routing only"
    limitations: str = "No verified pathology model is configured for this region."
    license: str = "CC-BY-NC-4.0 (FleXray weights; code is MIT)"
    intended_use: str = "Research input validation and routing only; not diagnosis"
    selectable: bool = False

    def as_dict(self) -> dict:
        data = asdict(self)
        data["body_part"] = self.body_part.value
        return data


_DISPLAY_NAMES = {
    BodyPart.chest: "Chest",
    BodyPart.ribs: "Ribs",
    BodyPart.shoulder: "Shoulder",
    BodyPart.clavicle: "Clavicle",
    BodyPart.humerus: "Humerus",
    BodyPart.elbow: "Elbow",
    BodyPart.forearm: "Forearm",
    BodyPart.wrist: "Wrist",
    BodyPart.hand: "Hand",
    BodyPart.finger: "Finger",
    BodyPart.pelvis_hip: "Pelvis / hip",
    BodyPart.femur: "Femur",
    BodyPart.knee: "Knee",
    BodyPart.lower_leg: "Lower leg (tibia / fibula)",
    BodyPart.ankle: "Ankle",
    BodyPart.foot: "Foot",
    BodyPart.cervical_spine: "Cervical spine",
    BodyPart.thoracic_spine: "Thoracic spine",
    BodyPart.lumbar_spine: "Lumbar spine",
    BodyPart.skull: "Skull",
    BodyPart.abdomen: "Abdomen (plain radiograph)",
}


CAPABILITIES = {
    part: ModelCapability(
        body_part=part,
        display_name=name,
        validation_model=PAN_ANATOMY_MODEL_ID,
    )
    for part, name in _DISPLAY_NAMES.items()
}
CAPABILITIES[BodyPart.chest] = ModelCapability(
    body_part=BodyPart.chest,
    display_name="Chest",
    validation_model="torchxrayvision/chestx-det-pspnet",
    pathology_model="torchxrayvision/densenet121-res224-all",
    analysis_available=True,
    task="Multi-label chest radiograph decision support",
    limitations="Research and educational use; findings require qualified clinical review.",
    license="Apache-2.0 library; source dataset terms apply",
    intended_use="Research and educational chest-radiograph decision support only",
    selectable=True,
)

for part in SUPPORTED_BODY_PARTS:
    CAPABILITIES[part] = ModelCapability(
        body_part=part,
        display_name=_DISPLAY_NAMES[part],
        validation_model=PAN_ANATOMY_MODEL_ID,
        pathology_model=MURA_MODEL_ID,
        analysis_available=False,
        task="Binary musculoskeletal abnormality signal",
        limitations=(
            "Does not identify a specific diagnosis or distinguish fracture, hardware, "
            "degenerative disease, lesion, or subluxation."
        ),
        license="Checkpoint inherits the MURA data-use terms; review before distribution",
        intended_use="Research and educational upper-extremity triage support only",
        selectable=True,
    )


def capability_for(body_part: BodyPart | str) -> ModelCapability:
    part = body_part if isinstance(body_part, BodyPart) else BodyPart(body_part)
    capability = CAPABILITIES[part]
    if part in SUPPORTED_BODY_PARTS:
        return replace(
            capability,
            analysis_available=settings.mura_weights.is_file(),
            limitations=(
                capability.limitations
                if settings.mura_weights.is_file()
                else f"A validated local checkpoint is required at {settings.mura_weights}."
            ),
        )
    return capability


def registry_payload() -> list[dict]:
    return [capability_for(part).as_dict() for part in BodyPart]

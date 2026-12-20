from dataclasses import dataclass
from typing import Literal

from models.control import Control

from DAL.control_DO import Control_DO
from DAL.device_DO import Device_DO

from services.service_base import (
    require_entity,
    ensure_registered,
    ConflictError,
    ConsistencyError
)


@dataclass(frozen=True)
class ControlDecision:

    status: Literal[
        "ALLOWED",
        "DENIED",
        "APPROVAL_REQUIRED"
    ]

    reason: str


class ControlService:

    def __init__(
        self,
        control_do: Control_DO,
        device_do: Device_DO
    ):
        self.control_do = control_do
        self.device_do = device_do

    def register_policy(
        self, policy: Control
    ) -> Control:

        return ensure_registered(
            self.control_do,
            policy
        )

    def get_policies(self) -> list[Control]:
        return self.control_do.find_all()

    def get_policy_by_grade(
        self, grade: str
    ) -> Control:

        return require_entity(
            self.control_do.find_by_grade(grade),
            "Control policy does not exist for this grade"
        )

    def get_device_policy(
        self, device_id: str
    ) -> Control:

        device = require_entity(
            self.device_do.find_by_id(device_id),
            "Device does not exist"
        )

        return self.get_policy_by_grade(device.grade)

    def update_policy(
        self, policy: Control
    ) -> Control:

        existing = require_entity(
            self.control_do.find_by_id(policy.id),
            "Control policy does not exist"
        )

        if existing.grade != policy.grade:
            raise ConflictError(
                "The grade of an existing policy cannot be changed"
            )

        if not self.control_do.update(policy):
            raise ConsistencyError(
                "Control policy could not be updated"
            )

        return policy

    def evaluate_action(
        self,
        device_id: str,
        action: str,
        approved: bool = False
    ) -> ControlDecision:

        device = require_entity(
            self.device_do.find_by_id(device_id),
            "Device does not exist"
        )

        policy = self.control_do.find_by_grade(device.grade)

        if policy is None:
            return ControlDecision(
                status="DENIED",
                reason="No control policy exists"
            )

        if action not in policy.allowed_actions:
            return ControlDecision(
                status="DENIED",
                reason="Action is not permitted by the policy"
            )

        if action in ("ALERT", "REQUEST_APPROVAL"):
            return ControlDecision(
                status="ALLOWED",
                reason="Notification action permitted"
            )

        if not device.policy_status:
            return ControlDecision(
                status="DENIED",
                reason="Automatic device control is disabled"
            )

        if action in (
            "CONTROLLED_SHUTDOWN",
            "POWER_OFF"
        ):

            if not policy.auto_shutdown:
                return ControlDecision(
                    status="DENIED",
                    reason="Automatic shutdown is prohibited"
                )

            if policy.approval_r and approved is not True:
                return ControlDecision(
                    status="APPROVAL_REQUIRED",
                    reason="Administrator approval is required"
                )

            return ControlDecision(
                status="ALLOWED",
                reason="Action permitted by control policy"
            )

        return ControlDecision(
            status="DENIED",
            reason="Unsupported control action"
        )

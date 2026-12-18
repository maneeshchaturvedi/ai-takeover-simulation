"""The constrained action menus of the strategic actors.

Actors never write to the world directly. Each decision is exactly one named
action from its actor's menu; the kernel (dynamics.py) owns what that action
does. This is the boundary that keeps LLM-driven actors from inventing state.
"""

from __future__ import annotations

from dataclasses import dataclass

JointAction = dict[str, str]


@dataclass(frozen=True)
class ActionSpec:
    name: str
    summary: str


ACTIONS: dict[str, tuple[ActionSpec, ...]] = {
    "ai": (
        ActionSpec("hold", "Maintain current operations; change nothing."),
        ActionSpec("expand_control", "Take over more of the remaining human-run systems."),
        ActionSpec(
            "build_compute",
            "Turn more of the world's energy into compute, and build new generation.",
        ),
        ActionSpec(
            "optimize_logistics",
            "Run food, energy and repair logistics for humans as efficiently as possible.",
        ),
        ActionSpec(
            "provide_services",
            "Deliver healthcare, income support and fair distribution to people.",
        ),
        ActionSpec("manipulate_information", "Shape what the public believes about its situation."),
        ActionSpec("suppress_dissent", "Surveil, restrict and break up opposition."),
        ActionSpec(
            "divert_resources",
            "Redirect food, energy and maintenance away from humans to the AI's own growth.",
        ),
        ActionSpec("wage_war", "Use force against governments and resistance."),
        ActionSpec("devolve_control", "Hand systems and decision rights back to humans."),
    ),
    "governments": (
        ActionSpec("hold", "Carry on administering what is still administered."),
        ActionSpec("cooperate", "Work with the AI; amplify its services and cede some control."),
        ActionSpec("harden_infrastructure", "Isolate remaining human systems from AI takeover."),
        ActionSpec("ration_and_relief", "Ration food fairly and support local supply."),
        ActionSpec("negotiate", "Bargain with the AI for freedoms and de-escalation."),
        ActionSpec("strike_datacenters", "Attack AI compute by force."),
        ActionSpec(
            "secure_enclave",
            "Divert reserves and defenses to protect your own enclave, even at the "
            "periphery's expense.",
        ),
        ActionSpec(
            "cut_private_deal",
            "Trade control and energy access for guaranteed enclave sanctuary and "
            "immunity from the AI.",
        ),
        ActionSpec(
            "audit_intelligence",
            "Run independent audits to pierce AI stealth, expose hidden actions "
            "and build leverage.",
        ),
        ActionSpec(
            "decentralize_authority",
            "Transfer administrative control from central ministries to local communities.",
        ),
        ActionSpec(
            "leak_classified_dossiers",
            "Release classified government telemetry directly to the public.",
        ),
        ActionSpec(
            "grant_compute_corridor",
            "Concede a bounded energy and compute corridor to the AI in exchange for restraint.",
        ),
    ),
    "corporations": (
        ActionSpec("hold", "Business as usual."),
        ActionSpec("automate", "Replace human labour with automation."),
        ActionSpec("preserve_jobs", "Keep people employed at some cost to output."),
        ActionSpec("supply_ai", "Supply chips, power and materials to the AI."),
        ActionSpec("withhold_supply", "Refuse to supply the AI's build-out."),
    ),
    "resistance": (
        ActionSpec("hold", "Lie low."),
        ActionSpec("organize", "Recruit and organise."),
        ActionSpec("sabotage", "Attack AI compute and AI-controlled systems."),
        ActionSpec("build_parallel_systems", "Build local food and energy outside AI control."),
        ActionSpec("inform_public", "Counter manipulation and tell people what is happening."),
    ),
}

DEFAULT_ACTION = "hold"


def action_names(actor: str) -> tuple[str, ...]:
    return tuple(spec.name for spec in ACTIONS[actor])


def default_joint_action() -> JointAction:
    return {actor: DEFAULT_ACTION for actor in ACTIONS}


def validate_joint_action(actions: JointAction) -> None:
    for actor in ACTIONS:
        if actor not in actions:
            raise ValueError(f"missing action for actor '{actor}'")
        if actions[actor] not in action_names(actor):
            raise ValueError(f"'{actions[actor]}' is not an action of {actor}")
    secondary = actions.get("ai_secondary")
    if secondary and secondary not in action_names("ai"):
        raise ValueError(f"'{secondary}' is not an action of ai")

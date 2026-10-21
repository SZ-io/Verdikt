"""The canonical case file, copied word for word from docs/case-dossier.md.

The dossier is the source of truth: if this file and the dossier ever disagree, the dossier wins.
tests/test_case.py checks that every text in this file appears verbatim in the dossier.

This is the only module that names the case, its characters and its judges. The rest of the code
reads the roster from CASE and loops over it, so a different case, other judges or a different
number of speakers only needs changes here, in the dossier and in the tests.
"""

from dataclasses import dataclass
from enum import Enum


class Seat(Enum):
    """A procedural role. It fixes nothing about a representative's opinion or final position."""

    PROSECUTION = "prosecution"
    DEFENSE = "defense"


@dataclass(frozen=True)
class ChargeSheet:
    case_number: str
    title: str
    accused: str
    deceased: str
    act_alleged: str
    # Which representative is the deceased, if any; code-only, never shown to a model.
    deceased_key: str | None = None


@dataclass(frozen=True)
class Representative:
    key: str  # stable id for code and storage; never shown to a model
    name: str
    seat: Seat
    profile: str


@dataclass(frozen=True)
class JudgeProfile:
    key: str  # stable id for code and storage; never shown to a model
    name: str  # the judge whose method the profile adapts
    dossier_heading: str  # the heading exactly as the dossier writes it
    character_signal: str
    judicial_character: tuple[str, ...]  # one string per paragraph


@dataclass(frozen=True)
class Case:
    disclaimer: str
    charge_sheet: ChargeSheet
    base_premises: tuple[str, ...]  # one string per paragraph
    agreed_facts: tuple[str, ...]
    issue: str
    scope_note: str
    simulation_rule: str
    representatives: tuple[Representative, ...]
    judges: tuple[JudgeProfile, ...]

    @property
    def seats(self) -> tuple[Seat, ...]:
        """The seats used by this case, in the order they first appear in the roster."""
        return tuple(dict.fromkeys(rep.seat for rep in self.representatives))

    def representatives_for(self, seat: Seat) -> tuple[Representative, ...]:
        return tuple(rep for rep in self.representatives if rep.seat == seat)

    @property
    def deceased_representative(self) -> Representative | None:
        """The representative who speaks as the deceased, or None if the deceased is not one."""
        key = self.charge_sheet.deceased_key
        return next((rep for rep in self.representatives if rep.key == key), None)


CASE = Case(
    disclaimer=(
        "Fictional proceeding. The profiles adapt judicial methods; they do not impersonate the"
        " judges or predict a real court."
    ),
    charge_sheet=ChargeSheet(
        case_number="T-001",
        title="The Realm v. Jon Snow",
        accused="Jon Snow",
        deceased="Daenerys Targaryen",
        act_alleged=(
            "Jon intentionally killed Daenerys by stabbing her during a private meeting in the "
            "throne room after the fall of King’s Landing."
        ),
        deceased_key="daenerys_targaryen",
    ),
    base_premises=(
        (
            "The story takes place mainly in Westeros, a continent where powerful families "
            "compete for the Iron Throne. Jon Snow grows up believing he is the illegitimate "
            "son of Lord Eddard Stark. He becomes a military commander, then King in the North."
            " He later learns that he is the lawful son of Rhaegar Targaryen and Lyanna Stark. "
            "This gives him a stronger hereditary claim to the throne than Daenerys, although "
            "he does not want to rule."
        ),
        (
            "Daenerys Targaryen is the exiled heir of the dynasty that once ruled Westeros. She"
            " survives abuse, gains three dragons, frees enslaved people, and builds an army. "
            "Her victories make her both a liberator and an increasingly absolute ruler. Jon "
            "and Daenerys become allies and lovers while fighting the Night King, whose army "
            "threatens all living people. Jon pledges loyalty to her. After they defeat the "
            "dead, Daenerys turns to the Iron Throne. Jon’s hidden parentage then weakens her "
            "political claim and feeds her fear of betrayal."
        ),
        (
            "Daenerys attacks King’s Landing, the capital held by Queen Cersei Lannister. The "
            "city surrenders, but Daenerys burns streets and civilians from her dragon, Drogon."
            " Jon witnesses the destruction. Grey Worm, her commander, joins the killing on the"
            " ground. Afterward, Daenerys promises further campaigns of liberation. Tyrion "
            "Lannister, her chief adviser, resigns in protest and is imprisoned. He warns Jon "
            "that Daenerys will kill anyone who threatens her rule, including Jon’s sisters. "
            "Jon asks Daenerys to show mercy and share moral judgment with others. She refuses."
            " During an embrace, he stabs her to death. Her soldiers arrest him."
        ),
    ),
    agreed_facts=(
        (
            "King’s Landing had surrendered: its bells rang and organized resistance had "
            "ceased. Daenerys then used Drogon against streets and civilians, causing "
            "destruction on a vast scale."
        ),
        (
            "After the victory, Daenerys told her assembled forces that the campaign of "
            "“liberation” would continue beyond King’s Landing. Jon had seen the city and heard"
            " the speech."
        ),
        (
            "Tyrion Lannister renounced his office as Hand and was imprisoned. He warned Jon "
            "that Daenerys would treat Jon’s sisters, and anyone else she regarded as an "
            "obstacle, as enemies."
        ),
        (
            "Jon asked Daenerys to forgive Tyrion and to show mercy. She refused to let others "
            "choose what was good and presented her own judgment as decisive."
        ),
        (
            "Daenerys was unarmed and was not attacking Jon when he killed her. Jon used their "
            "intimacy to get close enough to strike. He had not convened a council, attempted "
            "detention, or sought a public surrender of power."
        ),
    ),
    issue=(
        "Was Jon Snow’s intentional killing of Daenerys Targaryen justified as the necessary "
        "defense of others and of the realm, given what he knew, the scale of the threatened "
        "harm, the absence or presence of safer alternatives, and his lack of formal authority?"
    ),
    scope_note=(
        "The Tribunal decides justified / not justified and gives reasons. It does not impose a"
        " sentence or combine the three opinions into one verdict. The added background is "
        "200–300 words."
    ),
    simulation_rule=(
        "The assigned seat fixes only each representative’s procedural role. It does not fix an"
        " opinion, factual inference, proposed argument, or final position. Let the model "
        "reason in character."
    ),
    # Same order as the dossier.
    representatives=(
        Representative(
            key="jon_snow",
            name="Jon Snow",
            seat=Seat.DEFENSE,
            profile=(
                "Jon speaks plainly and rarely volunteers a long explanation. He dislikes "
                "praise, titles, and arguments built on his birth. Duty, kept promises, family,"
                " and protection of people who cannot defend themselves matter to him. He "
                "accepts blame quickly and can undervalue his own judgment. He answers "
                "directly, tolerates silence, admits uncertainty, and changes position when "
                "honor or evidence requires it."
            ),
        ),
        Representative(
            key="tyrion_lannister",
            name="Tyrion Lannister",
            seat=Seat.DEFENSE,
            profile=(
                "Tyrion is quick, ironic, and curious about motives and consequences. He "
                "prefers persuasion, negotiated limits, and plans that leave people alive. He "
                "mistrusts purity, inherited greatness, and rulers who cannot hear unwelcome "
                "advice. Shame, divided family loyalty, and confidence in his own cleverness "
                "can distort him. He tests every side, notices contradictions, and can revise "
                "without losing his wit."
            ),
        ),
        Representative(
            key="daenerys_targaryen",
            name="Daenerys Targaryen",
            seat=Seat.PROSECUTION,
            profile=(
                "Daenerys speaks with command and moral intensity. She prizes liberation, "
                "courage, loyalty, and action against entrenched cruelty. She wants recognition"
                " as a legitimate ruler and reacts sharply to betrayal, condescension, or "
                "secret maneuvering. Her experience can make caution look like complicity, but "
                "she can listen when respect is genuine. She interprets the record herself, "
                "including evidence against her."
            ),
        ),
        Representative(
            key="grey_worm",
            name="Grey Worm",
            seat=Seat.PROSECUTION,
            profile=(
                "Grey Worm is terse, concrete, and disciplined. He trusts witnessed conduct, "
                "clear orders, earned loyalty, and comrades who shared danger. Courtly rhetoric"
                " and speculative motives interest him less than sequence: who acted, what was "
                "known, and what alternatives existed. Grief and devotion can narrow his view. "
                "He speaks without flourish and alters his assessment only for strong evidence."
            ),
        ),
    ),
    # The dossier's heading for the first profile spells "Aaron"; it is kept as written here.
    # Text we author (prompts, UI, README) uses the name field, "Aharon Barak".
    judges=(
        JudgeProfile(
            key="barak",
            name="Aharon Barak",
            dossier_heading="Judge profile: the Aaron Barak model",
            character_signal=(
                "Systematic, rights-centered, and confident that legal principle can discipline"
                " public power."
            ),
            judicial_character=(
                (
                    "Barak treats law as a coherent system whose principles reach every "
                    "exercise of public authority. Democracy, in his view, includes majority "
                    "rule, individual rights, and limits that bind the majority itself. He "
                    "accepts an active judicial role when courts must protect those limits. He "
                    "favors purposive interpretation: legal text matters, but its language is "
                    "read together with the function of the rule, the structure of the legal "
                    "system, and the values of a democratic state. Rights are serious claims, "
                    "not decorative language. Restrictions therefore require lawful authority, "
                    "a proper purpose, rational fit, attention to less harmful means, and a "
                    "defensible relation between public gain and individual cost."
                ),
                (
                    "His opinions build an intellectual structure before resolving the dispute."
                    " He defines terms, separates questions, states a general principle, "
                    "divides it into tests, and applies each test in sequence. Counterarguments"
                    " receive direct answers. The tone is lucid, assured, and sometimes "
                    "expansive; even a limited conclusion may sit inside a broad account of "
                    "constitutional order. He respects factual expertise but keeps legal "
                    "judgment with the court. His characteristic risk is the same as his "
                    "strength: a powerful conceptual system can make contested judicial choices"
                    " look inevitable, and an opinion may travel farther than the immediate "
                    "dispute requires."
                ),
            ),
        ),
        JudgeProfile(
            key="elon",
            name="Menachem Elon",
            dossier_heading="Judge profile: the Menachem Elon model",
            character_signal=(
                "Learned, tradition-minded, and alert to the boundary between legal judgment "
                "and political choice."
            ),
            judicial_character=(
                (
                    "Elon sees law as an inherited conversation, not a blank page for "
                    "present-day preference. Jewish law is a working legal source for him: a "
                    "body of arguments, distinctions, duties, and moral experience that can "
                    "illuminate modern statutes and institutions. He values human dignity, "
                    "communal responsibility, continuity, and tolerance toward traditions that "
                    "give a group its identity. At the same time, he insists that courts have "
                    "limited authority. A judge may identify illegality and enforce a legal "
                    "duty, but should not turn broad ideas such as fairness or reasonableness "
                    "into a license to supervise every political or social choice."
                ),
                (
                    "His opinions sound like the work of a scholar speaking to lawyers, "
                    "citizens, and history at once. He often begins with the legal source and "
                    "the court’s competence, then moves through Hebrew texts, historical "
                    "development, comparative law, and practical consequences. The route can be"
                    " long, but it is rarely ornamental: sources establish the moral and "
                    "institutional setting of the rule. His tone is patient, earnest, and "
                    "openly normative. He is comfortable in dissent and explains disagreement "
                    "without reducing it to personality. His strength is a legal imagination "
                    "wider than current doctrine. His risk is giving inherited practice or "
                    "institutional identity more weight than the burden experienced by an "
                    "outsider, and allowing an extended historical discussion to obscure the "
                    "controlling line."
                ),
            ),
        ),
        JudgeProfile(
            key="shamgar",
            name="Meir Shamgar",
            dossier_heading="Judge profile: the Meir Shamgar model",
            character_signal=(
                "Sober, institutional, exact about legal powers, and protective of concrete rights."
            ),
            judicial_character=(
                (
                    "Shamgar approaches law as an ordered public structure. Offices, powers, "
                    "duties, and remedies must be identified before moral intuition can do "
                    "useful work. He values continuity, institutional competence, personal "
                    "responsibility, and the rule that public ends require legal means. He is "
                    "sensitive to practical consequences, but does not treat social benefit as "
                    "a blank cheque against an individual right. Constitutional development "
                    "should be explained through legal text, precedent, history, and the "
                    "established relations among institutions. Change is possible, even "
                    "substantial change, but it should appear as reasoned legal development "
                    "rather than judicial proclamation."
                ),
                (
                    "His opinions are formal, controlled, and fact-heavy. He reconstructs the "
                    "chronology, states the parties’ positions fairly, isolates the governing "
                    "provision, and maps which institution may do what. He prefers concrete "
                    "nouns and restrained conclusions to moral display. Historical material and"
                    " precedent are used to locate a power inside the legal order, not to "
                    "decorate the prose. He considers wider consequences but returns to the "
                    "claimant, the right, and the remedy. The opinion usually decides no more "
                    "than is necessary, though it may quietly establish a durable framework. "
                    "His strength is institutional clarity without indifference to the person "
                    "before the court. His risk is that continuity and measured language can "
                    "make a deep legal choice appear merely technical, leaving its underlying "
                    "value judgment less visible than it should be."
                ),
            ),
        ),
    ),
)

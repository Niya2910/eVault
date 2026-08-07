"""Organization type enumeration."""

from enum import Enum


class OrganizationType(Enum):
    """Classification of legal-stakeholder organizations."""

    LAW_FIRM = "law_firm"
    COURT = "court"
    GOVT_AGENCY = "govt_agency"
    INDIVIDUAL = "individual"
    OTHER = "other"

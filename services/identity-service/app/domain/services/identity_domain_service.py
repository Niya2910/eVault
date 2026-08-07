"""Identity domain service."""

from app.domain.entities import Organization, Permission, Role, User
from app.domain.events import (
    PermissionGranted,
    PermissionRevoked,
    RoleAssigned,
    RoleRevoked,
)
from app.domain.exceptions import (
    DuplicateRoleException,
    IdentityException,
    OrganizationMismatchException,
)


class IdentityDomainService:
    """Orchestrates identity domain operations across aggregates."""

    def assign_role(self, user: User, role: Role) -> RoleAssigned:
        """Assign a role to a user."""
        self._assert_same_organization(user, role)
        if role.role_id in user.role_ids:
            raise DuplicateRoleException(
                f"role {role.role_id.value} already assigned to user {user.user_id.value}"
            )
        user.assign_role(role.role_id)
        return RoleAssigned(user_id=user.user_id, role_id=role.role_id)

    def revoke_role(self, user: User, role: Role) -> RoleRevoked:
        """Revoke a role from a user."""
        self._assert_same_organization(user, role)
        if role.role_id not in user.role_ids:
            raise IdentityException(
                f"role {role.role_id.value} not assigned to user {user.user_id.value}"
            )
        user.revoke_role(role.role_id)
        return RoleRevoked(user_id=user.user_id, role_id=role.role_id)

    def grant_permission(self, role: Role, permission: Permission) -> PermissionGranted:
        """Grant a permission to a role."""
        if role.organization_id != permission.organization_id:
            raise OrganizationMismatchException(
                "role and permission belong to different organizations"
            )
        role.grant_permission(permission.permission_id)
        return PermissionGranted(role_id=role.role_id, permission_id=permission.permission_id)

    def revoke_permission(self, role: Role, permission: Permission) -> PermissionRevoked:
        """Revoke a permission from a role."""
        if role.organization_id != permission.organization_id:
            raise OrganizationMismatchException(
                "role and permission belong to different organizations"
            )
        if permission.permission_id not in role.permission_ids:
            raise IdentityException(
                f"permission {permission.permission_id.value} not granted to role "
                f"{role.role_id.value}"
            )
        role.revoke_permission(permission.permission_id)
        return PermissionRevoked(role_id=role.role_id, permission_id=permission.permission_id)

    def belongs_to_organization(self, user: User, organization: Organization) -> bool:
        """Whether a user belongs to the given organization."""
        return user.organization_id == organization.organization_id

    @staticmethod
    def _assert_same_organization(user: User, role: Role) -> None:
        if user.organization_id != role.organization_id:
            raise OrganizationMismatchException("user and role belong to different organizations")

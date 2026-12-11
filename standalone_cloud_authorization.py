"""Independent cloud verification grant for trusted authenticated Slack adapters.

No client-to-Slack identity mapping, command argument identity or implicit grants.
The existing provider administrator check remains in force.
"""
from standalone_identity import Authorization, Capability, Principal, Realm

def verify_cloud(verifier, authorization, principal, *, expected_team, administrators):
    if (type(authorization) is not Authorization or type(principal) is not Principal
            or principal.realm is not Realm.SLACK or principal.authority != expected_team
            or not expected_team or principal.subject not in administrators
            or not authorization.permits(principal,Capability.CLOUD_VERIFY)):
        raise PermissionError("Cloud verification not authorized")
    return verifier.verify(user_id=principal.subject, team_id=principal.authority,
                           expected_team=expected_team, administrators=administrators)

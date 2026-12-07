# Copyright 2026 Terradue
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from unittest.mock import patch

from invenio_rest_api_client.models import Contributor, Metadata, RoleId
from pydantic import AnyUrl
from transpiler_mate.api import (
    ContributorRole,
    Organization,
    Person,
    SoftwareApplication,
    TranspilerContext,
)

from invenio_publish.plugin import (
    InvenioPublisherOptions,
    _to_contributor,
    _to_creator,
    invenio_publish,
)


def _person() -> Person:
    return Person(
        given_name="Ada",
        family_name="Lovelace",
        email="ada@example.org",
        identifier="https://orcid.org/0000-0002-1825-0097",
        affiliation=Organization(
            name="Analytical Engine Institute",
            identifier="https://ror.org/03yrm5c26",
        ),
    )


def test_person_is_converted_to_contributor_with_other_role() -> None:
    contributor = _to_contributor(_person())

    assert isinstance(contributor, Contributor)
    assert contributor.person_or_org.name == "Lovelace, Ada"
    assert contributor.person_or_org.identifiers is not None
    assert contributor.person_or_org.identifiers[0].identifier == "0000-0002-1825-0097"
    assert contributor.role.id is RoleId.OTHER
    assert contributor.affiliations is not None
    assert contributor.affiliations[0].id == "03yrm5c26"
    assert contributor.affiliations[0].name == "Analytical Engine Institute"


def test_contributor_role_is_mapped_from_credit_role() -> None:
    contributor = _to_contributor(
        ContributorRole(
            role_name="Data curator",
            additional_type=AnyUrl("https://credit.niso.org/contributor-roles/data-curation/"),
            contributor=_person(),
        )
    )

    assert contributor.role.id is RoleId.DATACURATOR


def test_full_name_without_name_parts() -> None:
    person = Person(name="Ada Lovelace", email="ada@example.org")
    for result in (_to_creator(person), _to_contributor(person)):
        assert result.person_or_org.name == "Ada Lovelace"
        assert result.person_or_org.given_name is None
        assert result.person_or_org.family_name is None


def test_missing_publisher_is_omitted_from_published_metadata() -> None:
    metadata = SoftwareApplication.model_construct(
        name="Example workflow",
        description="Example description",
        software_version="1.0.0",
        identifier="10.1234/example.1",
        author=Person(name="Ada Lovelace", email="ada@example.org"),
    )
    context = TranspilerContext.model_construct(
        metadata=metadata, source=AnyUrl("https://example.org/workflow.cwl")
    )
    options = InvenioPublisherOptions.model_validate(
        {"base_url": "https://example.org", "auth_token": "test-token"}
    )
    with (
        patch("invenio_publish.plugin.InvenioClient"),
        patch("invenio_publish.plugin.create_a_new_version", return_value=None),
        patch("invenio_publish.plugin._finalize") as finalize,
    ):
        invenio_publish.execute(context, options)
    published = finalize.call_args.kwargs["invenio_metadata"]
    assert isinstance(published, Metadata)
    assert "publisher" not in published.model_dump(exclude_none=True)
    assert published.creators[0].person_or_org.name == "Ada Lovelace"

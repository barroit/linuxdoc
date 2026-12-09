# SPDX-License-Identifier: AGPL-3.0-or-later
"""\
cdomain
~~~~~~~

Replacement for the sphinx c-domain.  For user documentation see
:ref:`customized-c-domain`.

"""

from sphinx import addnodes
from sphinx.domains.c import CDomain as Base_CDomain
from sphinx.domains.c import ASTIdentifier, ASTNestedName
from sphinx.domains.c import CEnumObject, CStructObject, CUnionObject

# from sphinx.domains.c import CObject as Base_CObject

__version__ = "3.0"


# fixes https://github.com/sphinx-doc/sphinx/commit/0f49e30c51b5cc5055cda5b4b294c2dd9d1df573#r38750737


# class CObject(Base_CObject):  # pylint: disable=abstract-method
#     """Description of a C language object."""


# Keep file-scope C tags separate from ordinary identifiers.
tag_namespace = "__linuxdoc_tags"
tag_types = {"struct", "union", "enum"}


class TagObject:
    def run(self):
        env = self.env
        current = env.current_document
        root = env.domaindata["c"]["root_symbol"]
        parent = current.c_parent_symbol or root
        scope = root.add_name(
            ASTNestedName([ASTIdentifier(tag_namespace)], rooted=False)
        )
        current.c_parent_symbol = scope
        env.ref_context["c:parent_key"] = scope.get_lookup_key()
        try:
            return super().run()
        finally:
            current.c_parent_symbol = parent
            env.ref_context["c:parent_key"] = parent.get_lookup_key()

    def get_index_text(self, name):
        return super().get_index_text(name.removeprefix(tag_namespace + "."))


class StructObject(TagObject, CStructObject):
    pass


class UnionObject(TagObject, CUnionObject):
    pass


class EnumObject(TagObject, CEnumObject):
    pass


class CDomain(Base_CDomain):  # pylint: disable=abstract-method
    """C language domain with separate file-scope tag names."""

    directives = {
        **Base_CDomain.directives,
        "struct": StructObject,
        "union": UnionObject,
        "enum": EnumObject,
    }

    def _resolve_xref_inner(
        self, env, fromdocname, builder, typ, target, node, contnode
    ):
        resolve = super()._resolve_xref_inner
        tag_target = f".{tag_namespace}.{target.lstrip('.')}"

        # Sphinx uses the generic identifier role for types in signatures.
        if typ == "identifier" and node.parent is not None:
            siblings = node.parent.children
            index = siblings.index(node)
            if (
                index >= 2
                and isinstance(siblings[index - 1], addnodes.desc_sig_space)
                and isinstance(siblings[index - 2], addnodes.desc_sig_keyword)
            ):
                keyword = siblings[index - 2].astext()
                if keyword in tag_types:
                    typ = keyword

        # LinuxDoc emits explicit titles such as 'struct foo' with c:type.
        if typ == "type":
            keyword = contnode.astext().split(" ", 1)[0]
            if keyword in tag_types:
                typ = keyword

        if typ in tag_types:
            ref, obj_type = resolve(
                env, fromdocname, builder, typ, tag_target, node, contnode
            )
            return (ref, obj_type) if obj_type == typ else (None, None)

        ref, obj_type = resolve(
            env, fromdocname, builder, typ, target, node, contnode
        )

        # A function reference inside a tag's description must not bind
        # to the tag merely because the tag is in the current scope.
        if typ == "func" and obj_type in tag_types:
            return resolve(
                env, fromdocname, builder, typ,
                "." + target.lstrip("."), node, contnode
            )

        if typ == "type" and obj_type == "function":
            tag_ref, tag_type = resolve(
                env, fromdocname, builder, typ, tag_target, node, contnode
            )
            if tag_ref is not None:
                return tag_ref, tag_type

        if typ in {"type", "any", "member"} and ref is None:
            return resolve(
                env, fromdocname, builder, typ, tag_target, node, contnode
            )

        return ref, obj_type

    def get_objects(self):
        prefix = tag_namespace + "."
        for name, disp_name, obj_type, docname, anchor, priority in super().get_objects():
            yield (
                name.removeprefix(prefix), disp_name.removeprefix(prefix),
                obj_type, docname, anchor, priority,
            )


def setup(app):  # pylint: disable=missing-docstring

    app.add_domain(CDomain, override=True)
    return dict(
        version=__version__,
        parallel_read_safe=True,
        parallel_write_safe=True,
    )

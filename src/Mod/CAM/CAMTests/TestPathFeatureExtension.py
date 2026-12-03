# SPDX-License-Identifier: LGPL-2.1-or-later

import FreeCAD
import Part
import Path
import Path.Op.FeatureExtension as FeatureExtension
import CAMTests.PathTestUtils as PathTestUtils

from FreeCAD import Vector


class TestPathFeatureExtension(PathTestUtils.PathTestBase):
    def setUp(self):
        self.doc = FreeCAD.newDocument("TestPathFeatureExtension")

    def tearDown(self):
        FreeCAD.closeDocument(self.doc.Name)

    def test_extendCurvedFaceOpenEnd(self):
        """
        Extend the open end of a curved face, where its edge climbs in Z.
        """
        # a round part with a trough across its top: each end of the trough bottom is the
        # intersection of two cylinders, a 3D curve from z=15 to z=20
        disk = Part.makeCylinder(30, 20)
        trough = Part.makeCylinder(5, 80, Vector(-40, 0, 20), Vector(1, 0, 0))
        model = self.doc.addObject("Part::Feature", "Model")
        model.Shape = disk.cut(trough)

        faceIndex, face = next(
            (i, f)
            for i, f in enumerate(model.Shape.Faces, 1)
            if isinstance(f.Surface, Part.Cylinder) and f.Surface.Axis.x != 0
        )
        edgeIndex = next(
            i
            for i, e in enumerate(model.Shape.Edges, 1)
            if any(e.isSame(fe) for fe in face.Edges) and e.BoundBox.XMin > 20
        )
        self.assertFalse(Path.Geom.isHorizontal(model.Shape.Edges[edgeIndex - 1]))

        ext = FeatureExtension.Extension(
            None,
            model,
            "Face%d" % faceIndex,
            "Edge%d" % edgeIndex,
            FreeCAD.Units.Quantity(10, "mm"),
            FeatureExtension.Extension.DirectionNormal,
        )
        wire = ext.getWire()

        self.assertIsNotNone(wire)
        self.assertTrue(wire.isClosed())
        self.assertRoughly(wire.BoundBox.ZMin, 15, 0.001)
        self.assertRoughly(wire.BoundBox.ZLength, 0, 0.001)
        # the extension reaches outward, past the part
        self.assertRoughly(wire.BoundBox.XMax, 40, 0.5)

    def test_extendVerticalWireIsNone(self):
        """
        A chain of edges lying in a vertical plane has no extension, it must not raise.
        """
        model = self.doc.addObject("Part::Feature", "Model")
        # with this fillet on the far side, OCC gives a null 2D offset for the chain below
        box = Part.makeBox(40, 40, 20)
        bottomRight = [e for e in box.Edges if e.BoundBox.XMin > 39 and e.BoundBox.ZMax < 1e-6]
        model.Shape = box.makeFillet(6, bottomRight)

        faceIndex, face = next(
            (i, f) for i, f in enumerate(model.Shape.Faces, 1) if f.BoundBox.XMax < 1e-6
        )
        # the top, bottom and one vertical edge of the side face at x=0
        edgeNumbers = [
            i
            for i, e in enumerate(model.Shape.Edges, 1)
            if any(e.isSame(fe) for fe in face.Edges) and e.BoundBox.YMin < 1e-6
        ]
        self.assertEqual(len(edgeNumbers), 3)

        ext = FeatureExtension.Extension(
            None,
            model,
            "Face%d" % faceIndex,
            "Wire(%s)" % ",".join(str(i) for i in edgeNumbers),
            FreeCAD.Units.Quantity(10, "mm"),
            FeatureExtension.Extension.DirectionNormal,
        )

        self.assertIsNone(ext.getWire())

    def test_extendsOverSelectedArea(self):
        """
        An extension lying over the selected faces seen from above reaches into them.
        """
        floor = Part.makePlane(20, 40, Vector(10, 0, 10))
        area = FeatureExtension.selectedArea([floor])

        # whatever its height, a face over the floor extends over it
        over = Part.makePlane(4, 40, Vector(26, 0, 15))
        # a face next to the floor, sharing only an edge, extends past it
        past = Part.makePlane(20, 4, Vector(10, -4, 10))

        self.assertTrue(FeatureExtension.extendsOverArea([over], area))
        self.assertFalse(FeatureExtension.extendsOverArea([past], area))

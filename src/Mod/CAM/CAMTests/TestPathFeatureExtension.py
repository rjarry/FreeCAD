# SPDX-License-Identifier: LGPL-2.1-or-later

import FreeCAD
import Part
import Path.Op.FeatureExtension as FeatureExtension
import CAMTests.PathTestUtils as PathTestUtils


class TestPathFeatureExtension(PathTestUtils.PathTestBase):
    def setUp(self):
        self.doc = FreeCAD.newDocument("TestPathFeatureExtension")

    def tearDown(self):
        FreeCAD.closeDocument(self.doc.Name)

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

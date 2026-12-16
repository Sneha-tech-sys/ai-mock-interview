// Lazy-loaded MediaPipe face detector. The runtime (public/mediapipe) and the model
// (public/models) are served from this site; nothing is sent anywhere. Frames are
// analysed in the browser and only "how many faces, where" is used.
let detectorPromise = null;

export function loadFaceDetector() {
  if (!detectorPromise) {
    detectorPromise = (async () => {
      const { FaceDetector, FilesetResolver } = await import("@mediapipe/tasks-vision");
      const fileset = await FilesetResolver.forVisionTasks(`${import.meta.env.BASE_URL}mediapipe`);
      const options = (delegate) => ({
        baseOptions: { modelAssetPath: `${import.meta.env.BASE_URL}models/blaze_face_short_range.tflite`, delegate },
        runningMode: "VIDEO",
        minDetectionConfidence: 0.6,
      });
      try {
        return await FaceDetector.createFromOptions(fileset, options("GPU"));
      } catch {
        return FaceDetector.createFromOptions(fileset, options("CPU")); // no WebGL: slower but works
      }
    })();
    detectorPromise.catch(() => {
      detectorPromise = null; // allow a retry later
    });
  }
  return detectorPromise;
}

/**
 * Summarise one frame: number of faces, the main face's centre (0..1) and whether the
 * head is turned away (rough yaw from eye and nose keypoints).
 */
export function analyseFrame(detector, video, now, yawRatio) {
  const { detections } = detector.detectForVideo(video, now);
  const faces = detections.length;
  if (!faces) return { faces: 0 };
  const main = detections.reduce((a, b) => (b.boundingBox.width > a.boundingBox.width ? b : a));
  const box = main.boundingBox;
  const centre = {
    x: (box.originX + box.width / 2) / video.videoWidth,
    y: (box.originY + box.height / 2) / video.videoHeight,
  };
  let turned = false;
  const kp = main.keypoints; // rightEye, leftEye, noseTip, mouth, rightEar, leftEar (normalised)
  if (kp?.length >= 3) {
    const [re, le, nose] = kp;
    const eyeDist = Math.hypot(le.x - re.x, le.y - re.y);
    if (eyeDist > 0) turned = Math.abs(nose.x - (re.x + le.x) / 2) / eyeDist > yawRatio;
  }
  return { faces, centre, turned };
}

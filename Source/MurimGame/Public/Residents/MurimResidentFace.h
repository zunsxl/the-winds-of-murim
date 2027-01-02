#pragma once

#include "CoreMinimal.h"
#include "MurimResidentGazeModel.h"

/** The finished head and eyes of one frame, in the space of the mesh component, for tests and captures. */
struct FMurimResidentFace
{
	bool bPosed = false;
	double StanceYawDeg = 0.0; // Where the clip alone points the head, from the way the body faces
	double StancePitchDeg = 0.0;
	FVector StanceMiddleCm = FVector::ZeroVector; // Between the eyes before the head turns
	FVector PlaceCm = FVector::ZeroVector;        // What the eyes want to look at
	FVector LeftEyeCm = FVector::ZeroVector;
	FVector RightEyeCm = FVector::ZeroVector;
	FQuat HeadTurn = FQuat::Identity; // From the bind pose, where the face points along +Y
	FMurimResidentEyePair Eyes;
	FMurimResidentLookWeights LeftLook;
	FMurimResidentLookWeights RightLook;
	double Blink = 0.0;
};

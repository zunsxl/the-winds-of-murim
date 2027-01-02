#pragma once

#include "MurimResidentTypes.h"

/** Everything a resident's body can do (v0.4.0), named as in the asset path. */
enum class EMurimResidentMove : uint8
{
	Idle,
	Walk,
	Loaded,
	Frail,
	Snow,
	SitDown,
	Sit,
	StandUp,
	Eat,
	LieDown,
	Sleep,
	GetUp,
	Work,
	PickUp,
	PutDown,
	Sweep,
	DoorPush,
	DoorPull,
	DoorSlide,
	GestureOut,
	Salute,
	StumbleF,
	StumbleB,
	StumbleL,
	StumbleR,
	TakeOff,
	PutOn,
	Rest, // From here on while load and tools stand aside
	WalkBare,
	SitDownBare,
	SitBare,
	StandUpBare,
	FrailBare, // Without these two they take WalkBare
	SnowBare,
	Count
};

/** The joints that carry a thing apart from the body. */
enum class EMurimResidentCarrier : uint8
{
	LeftHand,  // ik_hand_l
	RightHand, // ik_hand_r
	Back,      // ik_hand_gun
	Spare,     // interaction
	Count
};

enum class EMurimResidentThing : uint8
{
	None,
	Bowl,
	Chopsticks,
	Broom,
	Bundle,
	Left, // The person's own, from here on
	Right,
	Load,
	Count
};

/** A stretch of the clip in shares of its length. A gait's may run past 1 into the next cycle. */
struct MURIMCORE_API FMurimResidentPlant
{
	double From01 = 0.0;
	double To01 = 1.0;
};

/** The facts about one clip of one person. */
struct MURIMCORE_API FMurimResidentClipSpec
{
	EMurimResidentMove Move = EMurimResidentMove::Idle;
	int32 Frames = 0;
	bool bLoop = false;
	double CycleCm = 0.0; // Of a gait
	bool bAside = false;  // Own load and tools are off the body throughout, so they have to be set down first
	FMurimResidentPlant Aside{0.0, 0.0}; // Taking them off or on, the part of the clip that shows them apart
	TArray<FMurimResidentPlant> Plant[2];
	EMurimResidentThing Carry[static_cast<int32>(EMurimResidentCarrier::Count)] = {};
};

/** One row of Content/Data/ResidentMoves.json. */
struct MURIMCORE_API FMurimResidentMoves
{
	int32 Id = 0;
	double SeatBackCm = 40.0;  // From the middle of the feet back to the middle of the seat
	double FeetCm[2] = {};     // The middle of the feet from the actor's origin, ahead and to the right
	double BedAheadCm = -75.0; // The middle of the bed from the middle of the feet
	double BedRightCm = 8.0;
	bool bDoze = false; // Sleeps seated. The hat does not allow a pillow
	bool bRightHand = false; // Opens doors with it. The clips are made for one hand, and the other keeps its thing
	TArray<FMurimResidentClipSpec> Clips;
	FString Unreadable;

	const FMurimResidentClipSpec* Find(EMurimResidentMove Move) const;
};

struct MURIMCORE_API FMurimResidentMovesConfig
{
	int32 SchemaVersion = 1;
	TArray<FMurimResidentMoves> People;

	const FMurimResidentMoves* Find(int32 Id) const;
};

/** How somebody answers a salute, and whether they make way. */
enum class EMurimResidentKind : uint8
{
	Labourer,
	Shopkeeper,
	Official,
	Fighter,
	Householder,
	ShrineAndWatch,
	Den
};

namespace MurimResidentMoves
{
/** "SitDown", as the files and the console spell it. */
MURIMCORE_API const TCHAR* NameOf(EMurimResidentMove Move);
MURIMCORE_API bool Parse(const FString& Name, EMurimResidentMove& Out);
MURIMCORE_API const TCHAR* NameOf(EMurimResidentThing Thing);
MURIMCORE_API bool Parse(const FString& Name, EMurimResidentThing& Out);
/** The joint's name in the rig. */
MURIMCORE_API const TCHAR* JointOf(EMurimResidentCarrier Carrier);
MURIMCORE_API bool IsGait(EMurimResidentMove Move);
/** The gait whose clip for free hands this is, or the move itself. */
MURIMCORE_API EMurimResidentMove WithThings(EMurimResidentMove Move);
MURIMCORE_API bool IsLoop(EMurimResidentMove Move);
MURIMCORE_API EMurimResidentKind KindOf(int32 Id);
/** At most this fast, whatever the clip's stride. */
MURIMCORE_API double PaceCmPerSec(EMurimResidentMove Gait, bool bLoaded);

/** Drops people and clips that make no sense and says who. Never fails as a whole except for a wrong schema. */
MURIMCORE_API FMurimConfigValidationResult Validate(FMurimResidentMovesConfig& Config);
} // namespace MurimResidentMoves

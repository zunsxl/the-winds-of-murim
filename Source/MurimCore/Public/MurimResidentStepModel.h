#pragma once

#include "Math/Vector.h"
#include "MurimCoreTypes.h"

/**
 * The feet of one resident. World space is centimetres with yaw from +X towards +Y. Body space has X ahead and Y to the
 * person's own right. A print is the ground below the ankle of a flat sole and the way the sole has turned from the
 * stance.
 */
struct MURIMCORE_API FMurimResidentPrint
{
	FVector PlaceCm = FVector::ZeroVector;
	double YawDeg = 0.0;
};

/** The shoe and leg of one side as the stance holds them. */
struct MURIMCORE_API FMurimResidentShoe
{
	double HeelBackCm = 6.0; // From the ankle to the point the heel rolls over
	double BallAheadCm = 11.5;
	double ToeAheadCm = 18.0;
	// The outline of the sole, for the ground below it. To the right of the way from ankle to ball is positive.
	double BackCm = 6.0;
	double HeelAsideCm = 0.0;
	double BallAsideCm = 0.0;
	double Outward = 1.0;  // -1 for the left foot
	double AheadDeg = 0.0; // Body space, where the stance points this shoe
	double AnkleUpCm = 9.3;
	double BallUpCm = 3.9;
	double RadiusCm = 4.5;
	double LegCm = 82.0; // Thigh and shin
};

/** What the body clip asks of one foot. Prints and the hip are in body space. */
struct MURIMCORE_API FMurimResidentFootAsk
{
	FMurimResidentPrint Now;
	FMurimResidentPrint Landing; // Where the sole stands at the start of its next plant
	FMurimResidentPrint Rest;    // In the clip that follows once the body has stopped
	FVector HipCm = FVector(0.0, 0.0, 87.0);
	double Swing01 = 0.0;                  // How much of the swing is over
	double LeftSec = 0.0;                  // Until it lands
	double LeftCm = 0.0;                   // What the body covers until then
	FVector DriftCm = FVector::ZeroVector; // What it comes back by until then after leaning, in the world
	double StrideCm = 0.0;                 // What the body covers from one plant to the next
	double LiftCm = 0.0;
	double PitchDeg = 0.0; // Above 0 the heel is up and the ball stays, below 0 the toes are up over the heel
	bool bPlanted = true;
	bool bFree = false; // The clip has taken the foot off the ground for good, as in bed
};

struct MURIMCORE_API FMurimResidentStepInput
{
	double DeltaSec = 0.0;
	FVector BodyCm = FVector::ZeroVector;
	double BodyYawDeg = 0.0;
	FVector VelocityCmPerSec = FVector::ZeroVector;
	double YawRateDegPerSec = 0.0;
	double YawLeftDeg = 0.0; // What is left of the present turn, with its sign
	double StopInCm = -1.0;  // Where the body comes to rest, or below 0 when that is not known
	double StepSec = 0.30;   // For a step that no clip has
	bool bGait = false;
	bool bLane = false;
	FVector SwayStepCm = FVector::ZeroVector; // A step back from a leaf, independent of the route stop
	FMurimResidentFootAsk Feet[2];            // Left, right
};

/** The ground below one sole. */
struct MURIMCORE_API FMurimResidentGround
{
	FVector PlaceCm = FVector::ZeroVector; // May lie a little along the foot from where it was asked, clear of an edge
	double SlopeDeg = 0.0;                 // Along the sole, above 0 when the toes are higher
};

/** Measured by the actor, or by a test. */
class MURIMCORE_API IMurimResidentGround
{
public:
	virtual ~IMurimResidentGround() = default;
	/** AheadDeg is the world yaw of the shoe itself. */
	virtual FMurimResidentGround SoleAt(const FVector& PlaceCm, double AheadDeg,
	                                    const FMurimResidentShoe& Shoe) const = 0;
	virtual double HeightAt(const FVector& PlaceCm) const = 0;
};

/** Where one foot is in this frame. */
struct MURIMCORE_API FMurimResidentFootPose
{
	FMurimResidentPrint Print; // World, on the ground line. The lift comes on top
	double SlopeDeg = 0.0;
	double LiftCm = 0.0;
	double PitchDeg = 0.0;
	double ToesFree01 = 0.0; // How far the toes follow a raised heel instead of lying flat
	double Weight = 1.0;     // 0 leaves the foot to the clip
	bool bPlanted = true;
	double Unloaded01 = 0.0; // Allow the knee to keep a little bend while the shoe is up
};

/**
 * Keeps a planted sole on its place in the world and moves it only by a step (v0.4.0). In a gait the clip says when a
 * foot swings. Everywhere else a foot steps as soon as it stands too far from where it should, one at a time.
 */
class MURIMCORE_API FMurimResidentStepModel
{
public:
	void Configure(const FMurimResidentShoe& Left, const FMurimResidentShoe& Right);
	/** Both feet stand where the clip has them. For the first frame, and for a body that was put somewhere else. */
	void Seat(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground);
	void Step(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground);

	const FMurimResidentFootPose& GetFoot(int32 Side) const
	{
		return Feet[Side].Pose;
	}
	/** What the whole body moves by so that both legs reach the ground, in the world. */
	const FVector& GetBodyShiftCm() const
	{
		return ShiftCm;
	}
	/** Both feet are down and stand where the clip wants them. */
	bool IsSettled() const
	{
		return bSettled;
	}
	int32 CountSteps() const
	{
		return Steps;
	}

private:
	enum class EMode : uint8
	{
		Planted,
		Swing, // Led by the clip
		Step,  // On its own
		Free
	};

	struct FFoot
	{
		FMurimResidentFootPose Pose;
		FMurimResidentPrint From;
		FMurimResidentPrint To;
		FVector AskedCm = FVector::ZeroVector; // Where the ground was last measured for this landing
		FVector GroundShiftCm = FVector::ZeroVector;
		FVector CarryCm = FVector::ZeroVector; // Wears off until the foot lands, so that a new goal never jerks it
		FVector CatchUpCm = FVector::ZeroVector;
		FVector AroundCm = FVector::ZeroVector;
		double CarryYawDeg = 0.0;
		double CarrySlopeDeg = 0.0;
		double FromSlopeDeg = 0.0;
		double ToSlopeDeg = 0.0;
		double Share01 = 0.0;
		double LiftedAt01 = 0.0;
		double LastPitchDeg = 0.0;
		double StepSize = 1.0;
		double Seconds = 0.3;
		double ClearGoalCm = 0.0;
		double ClearCm = 0.0; // On top of the usual lift, for what lies on the way
		EMode Mode = EMode::Planted;
		bool bOfGait = false;
	};

	bool IsInAir(int32 Side) const
	{
		return Feet[Side].Mode == EMode::Swing || Feet[Side].Mode == EMode::Step;
	}
	void ReadCourse(const FMurimResidentStepInput& Input);
	FMurimResidentPrint PlaceAhead(const FMurimResidentStepInput& Input, const FMurimResidentPrint& Local, double Cm,
	                               double Sec) const;
	FMurimResidentPrint LandingOf(const FMurimResidentStepInput& Input, int32 Side) const;
	FMurimResidentPrint RestingPlace(const FMurimResidentStepInput& Input, int32 Side, double Sec) const;
	void Lift(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground, int32 Side, EMode Mode);
	void Aim(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground, int32 Side, bool bFirst);
	void MeasureWay(const IMurimResidentGround& Ground, FFoot& Foot, bool bLane) const;
	void MoveFoot(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground, int32 Side);
	void Land(FFoot& Foot);
	void RoundShoe(const FMurimResidentStepInput& Input, int32 Side);
	FMurimResidentGround LandingOnGround(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground,
	                                     int32 Side, const FMurimResidentPrint& Goal) const;
	void LiftAndPitch(const FMurimResidentStepInput& Input, int32 Side);
	void FollowClip(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground, int32 Side);
	void ChooseStep(const FMurimResidentStepInput& Input, const IMurimResidentGround& Ground);
	double Urge(const FMurimResidentStepInput& Input, int32 Side) const;
	double Turns(const FMurimResidentStepInput& Input, int32 Side) const;
	FVector KeepApart(const FMurimResidentStepInput& Input, int32 Side, const FMurimResidentPrint& Print) const;
	FMurimResidentPrint PathAt(const FFoot& Foot, double Share01) const;
	double LoadOn(int32 Side) const;
	double LevelOf(const FMurimResidentStepInput& Input) const;
	double LiftHeel(const FMurimResidentStepInput& Input, int32 Side);
	void FollowTread(const FMurimResidentStepInput& Input);
	void SettleBody(const FMurimResidentStepInput& Input);
	double RoomFor(const FMurimResidentStepInput& Input, int32 Side, double PitchDeg, FVector& Pull) const;

	FMurimResidentShoe Shoes[2];
	FFoot Feet[2];
	FVector ShiftCm = FVector::ZeroVector;
	double LevelCm = 0.0; // Of the body over its input, smoothed over stairs
	double LastBodyZCm = 0.0;
	double LevelSpeedCmPerSec = 0.0;
	double DropCm = 0.0;
	double RecoveryCmPerSec = 0.0;
	FVector PullCm = FVector::ZeroVector;
	double CourseDeg = 0.0;
	double CourseRate = 0.0;
	int32 LastSide = 1;
	int32 Steps = 0;
	bool bCourse = false;
	bool bSettled = true;
};

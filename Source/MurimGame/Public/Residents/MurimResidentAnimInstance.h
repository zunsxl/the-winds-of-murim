#pragma once

#include "Animation/AnimInstance.h"
#include "CoreMinimal.h"
#include "MurimResidentGazeModel.h"
#include "Residents/MurimResidentFace.h"
#include "MurimResidentAnimInstance.generated.h"

class AMurimHeroCharacter;
class FMurimResidentPlayer;
class UAnimSequence;
enum class EMurimResidentMove : uint8;
enum class EMurimResidentThing : uint8;
struct FMurimResidentClipSpec;
struct FMurimResidentReach;

/** Fittings for the clothes and tools used by the live households. */
enum class EMurimResidentFit : uint8
{
	Ordinary,
	Pot,
	Silk,
	Crate,
	Thread
};

/** Adjust the seated reach for a particular setting. Grip offsets are cm towards the dishes,
 * to the diner's right and up. The resting hand adjustment is in mesh space. */
struct FMurimMealReach
{
	double LeanDeg = 0.0;
	double TurnDeg = 0.0;
	double WristDeg = 0.0;
	double ChinDeg = 0.0;
	FVector Bowl = FVector(-5.5, 0, 4.5);
	FVector Sticks = FVector(-2.0, 1.0, 3.2);
	FVector RestLeft = FVector::ZeroVector;
	double Arc = 12.0;
	double UnderBowlCm = 3.5;
	FVector OverTable = FVector(-6, 0, 2);
};

/** Plays the body, keeps the soles where they stand and turns head, eyes and lids on top. No Blueprint graph. */
UCLASS(Transient)
class MURIMGAME_API UMurimResidentAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	UMurimResidentAnimInstance();
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Gives this body its person. Two seeds never blink or breathe together. */
	void Configure(const FMurimResidentEyes& Eyes, uint64 Seed, UAnimSequence* InStance, UAnimSequence* InWalk);
	/** One more move for this body. A clip for another skeleton is refused. */
	bool AddClip(const FMurimResidentClipSpec& Spec, UAnimSequence* Clip);
	/** What two steps of this gait cover, or 0 without a usable clip. */
	double GetCycleCm(EMurimResidentMove Gait) const;
	/**
	 * How far ahead of the body that wrist can come, from where the clip has the shoulder. Wrist says how far to the
	 * right and how high it has to be, and comes back higher for somebody whose arm does not go down that far. TurnDeg
	 * is how far the body is turned from that way ahead, to its right. OutOfReachCm when the wrist is too far to the
	 * side or below for this arm, however near the body comes.
	 */
	static constexpr double OutOfReachCm = -1.0e6;
	double GetReachCm(EMurimResidentMove Move, bool bLeft, double Share01, FVector& WristCm,
	                  double TurnDeg = 0.0) const;
	/** Time passes for the rules. Whether anybody has made a pose for it shows in IsPosed. */
	void CountUnposed(double Seconds)
	{
		UnposedSec += Seconds;
		++UnposedFrames;
	}
	/** Hands and feet are where the rules think they are. Nobody makes poses for people out of sight. */
	bool IsPosed() const
	{
		return UnposedSec < 0.25 || UnposedFrames <= 2; // One long frame of somebody in view is no absence
	}
	double GetPointingYawDeg(EMurimResidentMove Move) const;
	/** Where a clip has a joint, in the space of the mesh. */
	bool ReadJoint(EMurimResidentMove Move, FName Name, double Share01, FTransform& Out) const;
	/** Back to the delivered stance and walk. */
	void ForgetClips();
	void ForgetClip(EMurimResidentMove Move);
	/** 0 when the person has no such clip. */
	double GetLengthSec(EMurimResidentMove Move) const;
	double GetWalkCycleCm() const
	{
		return WalkCycleCm;
	}
	/** Blends over to this clip. The feet step wherever it has them elsewhere. */
	void Play(EMurimResidentMove Move, double Seconds = 0.0);
	/** Poses the end of a clip that has run out unseen. The engine makes no poses for people nobody looks at. */
	void CatchUp();
	EMurimResidentMove GetMove() const;
	void SkipTo(double Seconds);
	/** The present clip has not taken over the whole body yet. */
	bool IsBlending() const;
	/** Of the ground below a gait. The clip runs by distance, not by time. */
	void SetWalkingSpeed(double SpeedCmPerSec, double StrideShare = 1.0);
	/** What the pose needs to know ahead of time: where the body stops, or below 0, and how far it still turns. */
	void SetWayAhead(double StopInCm, double YawLeftDeg);
	/** For this step only. The eyes lead the last stride around a tight corner to a closed door. */
	void GlanceAtDoor(double TurnDeg)
	{
		DoorGlanceDeg = TurnDeg;
	}
	void SetStepSeconds(double Seconds);
	void SetSeatLift(double Cm);
	/** While sitting sideways on a drum, turn the shoulders towards the table. */
	void SetMealTurn(double YawDeg);
	void SetLaneSeed(TOptional<uint64> Seed);
	void PlantAtDestination();
	void FitMeal(const FMurimMealReach& Reach);
	void FitBed(const FVector& BedHandCm);
	/** Position of the grasp joint while its dish or broom rests in the house. */
	void ReachFrom(EMurimResidentThing Thing, const FTransform& Place, const FTransform& InGrip);
	void SetHandoffTime(double SecondsFromEdge);
	/** Reach forward to clear the face, sliding each grip along the shaft in centimetres. */
	void FitBroom(const FQuat& InGrip, double Forward, double Upper, double Lower);
	void FitHandwork(EMurimResidentFit Fit);
	void FitCrate(const FTransform& InGrip);
	void SetSway(const FVector& GoalCm, double Seconds);
	FVector GetSway() const;
	void SetReach(const FMurimResidentReach& Reach);
	const FMurimResidentReach& GetReach() const;
	/** Restore the stance at a session boundary even if the pose is no longer ticking. */
	void ResetWalk();
	/** In the stance with both soles down and settled. */
	bool IsStanding() const;
	/** The feet as they were last placed, for tests and captures. */
	const FMurimResidentPlayer& GetPlayer() const
	{
		return *Player;
	}
	/** A place in the world that stays where it is. */
	void LookAt(const FVector& PlaceCm);
	/** The hero's eyes, read anew for every pose. This body then waits for hers, or its eyes would trail by a frame. */
	void LookAtHero(const AMurimHeroCharacter& InHero);
	void LookAway();
	bool IsAskedToLook() const
	{
		return Hero.IsValid() || Target.IsSet();
	}
	/** Whether eyes and head would arrive at this place from the stance. */
	bool CanLookAt(const FVector& PlaceCm) const;

	/** The finished head and eyes of the last pose. */
	const FMurimResidentFace& GetFace() const;
	const FMurimResidentGazePose& GetGaze() const;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	FMurimResidentGazeInput ReadInput(const FMurimResidentFace& Face, const TOptional<FVector>& PlaceCm) const;
	void LeaveHero();

	void StepFace(float DeltaSeconds);
	void FollowHands(FMurimResidentGazeInput& Input, const FMurimResidentFace& Face) const;
	void ShowSlim(double Share01);
	/** Both hands in body space. */
	bool ReadHands(EMurimResidentMove Move, double Share01, FVector (&OutCm)[2]) const;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAnimSequence>> Clips; // The player holds plain pointers to these

	TSharedPtr<FMurimResidentPlayer> Player;
	double WalkCycleCm = 0.0;
	double StopInCm = -1.0;
	double YawLeftDeg = 0.0;
	double DoorGlanceDeg = 0.0;
	double StepSec = 0.30;
	double UnposedSec = 0.0;
	int32 UnposedFrames = 0;
	double SeatLiftCm = 0.0;
	double MealTurnDeg = 0.0;
	double Asleep01 = 0.0;
	double Slim01 = 0.0;
	FMurimResidentGazeModel Model;
	TOptional<FVector> Target;
	TWeakObjectPtr<const AMurimHeroCharacter> Hero;
};

#pragma once

#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimClips.h"
#include "Hero/MurimHeroAnimDirector.h"
#include "Hero/MurimHeroAnimLean.h"
#include "Hero/MurimHeroArmGuard.h"
#include "Hero/MurimHeroFeet.h"
#include "Hero/MurimHeroGiveWay.h"
#include "Hero/MurimHeroHair.h"

/** Everything the worker needs for one frame, copied from the game thread. */
struct FMurimHeroPoseInput
{
	FMurimHeroScore Score;
	FMurimHeroFootGoal Goals[2];
	FTransform ComponentToWorld;
	double Dt = 0.0;
	double FacingYawDeg = 0.0;
	double TorsoLeadDeg = 0.0;
	double TurnLeftDeg = 0.0; // From FacingYawDeg to where the turn ends
	FMurimHeroLeanNow Lean;
	double SpeedCmPerSec = 0.0;
	double BrakeLeftSec = 0.0;
	FVector VelocityCmPerSec = FVector::ZeroVector; // Of the body, with the rise of a slope or a flight
	FVector WindCmPerSec2 = FVector::ZeroVector;
	bool bSnap = false;    // A teleport or a fresh start: nothing carries over
	bool bStalled = false; // The frame took longer than Dt says, so the way she went tells no speed
	bool bUseFeet = true;
};

/** What the pose ended up as, copied back to the game thread. */
struct FMurimHeroPoseResult
{
	FMurimHeroPrint Prints[2]; // World, measured on the final foot bones
	bool bPlanted[2] = {false, false};
	bool bScorePlanted[2] = {false, false}; // What the clips asked for in the same frame
	bool bOutOfReach[2] = {false, false};
	double SlackCm[2] = {0.0, 0.0}; // What a planted leg could still give with its heel right up
	FMurimHeroReach Reach;
	bool bValid = false;
};

/** One part of her that runs ahead into a turn. */
struct MURIMGAME_API FMurimHeroLead
{
	/** Goes after the lead that is wanted. */
	void Follow(double WantDeg, double HalfLifeSec, const FMurimHeroPoseInput& Input);
	/** What another wish changes in one step is added here and fades. */
	double CarryOver(double SuddenDeg, double SuddenDegPerSec, const FMurimHeroPoseInput& Input);

	double Deg = 0.0;
	double Speed = 0.0;

private:
	double CarryDeg = 0.0;
	double CarrySpeed = 0.0;
};

/** Blends clips, carries old poses over, leads with the torso and stands the legs on their goals. Worker thread. */
class MURIMGAME_API FMurimHeroPoser
{
public:
	using FSampler = FMurimHeroClipSet::FSampler;

	void Init(const FMurimHeroRig& InRig);
	/** Writes a local pose for every bone. With no time passing it returns the pose it gave before. */
	void Evaluate(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, FSampler Sampler);
	const TArray<FTransform>& GetLocal() const
	{
		return FinalLocal;
	}
	const TArray<FTransform>& GetComponent() const
	{
		return Component;
	}
	const FMurimHeroPoseResult& GetResult() const
	{
		return Result;
	}
	const FMurimHeroRig& GetRig() const
	{
		return Rig;
	}

private:
	/** What is left of the old pose on one bone. Fades out over the new clip. */
	struct FCarry
	{
		FVector Turn = FVector::ZeroVector;
		FVector TurnSpeed = FVector::ZeroVector;
		FVector Move = FVector::ZeroVector;
		FVector MoveSpeed = FVector::ZeroVector;
		double HalfLifeSec = 0.05;
	};

	/** What the clips do by themselves in the next moment of a contact, so that it is not done twice. */
	struct FSoon
	{
		double HipsCm = 0.0;  // How far they sink. Never above zero
		double HeelDeg = 0.0; // How far it comes up, as a pitch. Never above zero
		double ReachCm = 0.0; // How far the leg stretches then
	};

	void Mix(const FMurimHeroClipSet& Clips, const FMurimHeroScore& Score, bool bEarlier, FSampler Sampler,
	         TArray<FTransform>& Out);
	/** Turns everything that hangs from the root back by what the clip has turned the hips. */
	void TakeOffTurn(double TurnedDeg, TArray<FTransform>& InOutLocal) const;
	void FindEarlier(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, FSampler Sampler);
	void BeginCarry(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, FSampler Sampler);
	void ApplyCarry(double Dt);
	void Compose(const FMurimHeroPoseInput& Input);
	/** Arms and legs working for balance in a long fall, as a turn in component space. */
	FQuat FallTurn(int32 Bone, double FacingDeg) const;
	/** This share of the trunk's lean, as a turn in component space. */
	static FQuat LeanTurn(const FMurimHeroLeanNow& Lean, const FQuat& Face, double Share);
	void BalanceArm(const FMurimHeroPoseInput& Input, int32 Side);
	void FollowThrough(const FMurimHeroPoseInput& Input, int32 Side, double BehindDeg);
	void EaseLead(const FMurimHeroPoseInput& Input);
	void LevelHead(FTransform& Head, double YawDeg) const;
	void PlaceFeet(const FMurimHeroPoseInput& Input);
	void SeparateSwing(const FMurimHeroPoseInput& Input, const FVector (&Normals)[2],
	                   FMurimHeroPrint (&InOutWanted)[2]);
	void SandalRoom(const FMurimHeroPoseInput& Input, const FVector (&Normals)[2], const FMurimHeroPrint (&Print)[2],
	                FVector (&OutBy)[2]) const;
	void ClearSandals(const FMurimHeroPoseInput& Input, const FVector (&Normals)[2], FMurimHeroPrint (&InOutWanted)[2]);
	void LimitHipsForSupport(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
	                         const FVector (&Normals)[2]);
	void MarkFeetDirty();
	void WriteFinalLocal();
	void ReportReach(const FMurimHeroPoseInput& Input);
	/** How far the hips go to stand over her feet, where a rim or a flight keeps those from their usual place. */
	FVector WantedShiftCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2]) const;
	/** A sharp turn on level ground, where a foot may be left beside her. */
	static bool Turns(const FMurimHeroPoseInput& Input)
	{
		return Input.Score.bMayLag && OnLevel(Input) > 0.0;
	}
	FVector LagCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2]) const;
	void TranslatePelvis(const FVector& Offset);
	/** The ground or a wall can change her speed from one frame to the next. Her hips take a moment to follow. */
	void KeepHipsGoing(const FMurimHeroPoseInput& Input);
	void ShiftHips(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2]);
	double WantedPelvisCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
	                      const FVector (&Normals)[2]) const;
	/** How high the hips may be for the planted feet to stay in reach a moment from now. */
	double PelvisAheadCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
	                     const FVector (&Normals)[2], double NowCm) const;
	/** How far a leg may stretch: short of straight, or as straight as the clip has it. */
	double ReachCm(int32 Side, double OwnCm) const;
	double ReachCm(int32 Side) const
	{
		return ReachCm(Side, OwnReachCm[Side]);
	}
	/**
	 * One with both feet on level ground, as in the clips. Zero on a slope, on two treads or at the edge of something,
	 * where the hips have more to do than the clip knows.
	 */
	static double OverPaving(const FMurimHeroPoseInput& Input, double ToleranceCm);
	static double OnLevel(const FMurimHeroPoseInput& Input);
	static double OnSlope(const FMurimHeroPoseInput& Input);
	double ByOwnReachCm(int32 Side, const FMurimHeroPrint& Wanted, const FVector& Normal) const;
	FSoon ReadAhead(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, int32 Side, double Sec) const;
	void LookAhead(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input);
	void EaseReach(int32 Side, const FVector& Hip, const FVector& Normal, double Share,
	               FMurimHeroPrint& InOutPrint) const;
	void RecoverHeel(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
	                 FMurimHeroPrint& InOutPrint) const;
	void LevelToes(const FMurimHeroPoseInput& Input, int32 Side, double HeightCm, const FVector& Normal);
	/** Leans the heel for where the leg will be in a moment, because it takes time to come up without a snap. */
	double HeelPitchDeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print,
	                    const FVector& Normal) const;
	/** The pitch at which a foot in the air gets over the edge it is passing, with its toes and with its heel. */
	double PassingPitchDeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print,
	                       const FVector& Normal) const;
	void KeepOffGround(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Wanted,
	                   FMurimHeroPrint& InOutPrint) const;
	/** A knee has to slow down before it is straight. So a foot in the air may come a little short for a moment. */
	void BendForStrike(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
	                   FMurimHeroPrint& InOutPrint) const;
	void BrakeKnee(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal, double GroundZ,
	               FMurimHeroPrint& InOutPrint) const;
	double KneeAt(const FMurimHeroLeg& Leg, double ReachSq) const;
	void EaseOverEdge(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
	                  FMurimHeroPrint& InOutPrint) const;
	void RollHeel(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal, FMurimHeroPrint& InOutPrint);
	void SolveLeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Wanted, const FVector& Normal);
	void ReportLeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print, const FVector& Normal);

	FMurimHeroRig Rig;
	FMurimHeroHair Hair;
	FMurimHeroArmGuard ArmGuard;
	TArray<FTransform> Target;
	TArray<FTransform> Scratch;
	TArray<FTransform> Earlier;
	TArray<FTransform> NextPose;
	TArray<FTransform> Posed; // Clips with the old pose carried over, before any solver
	TArray<FTransform> LastPosed;
	TArray<FTransform> OlderPosed;
	TArray<FCarry> Carries;
	TArray<FTransform> Component;
	TArray<FTransform> FinalLocal;
	TArray<uint8> BaseDirtyBones; // Head + hair bones that always need local recomputation from component space
	TArray<uint8> DirtyBones;     // Per-frame union of BaseDirtyBones plus spine lead, fall limbs, pelvis and legs
	FMurimHeroPoseResult Result;
	double LastDt = 1.0 / 60.0;
	double PelvisCm = 0.0;
	double AnkleRoomCm[2] = {};
	double AnkleRoomSpeed[2] = {};
	FVector SandalCm[2] = {FVector::ZeroVector, FVector::ZeroVector}; // Aside for the other one, in component space
	FVector ShiftCm = FVector::ZeroVector; // Of the hips along the ground, in component space
	FVector ShiftSpeed = FVector::ZeroVector;
	double PelvisSpeed = 0.0;
	FVector BodyCm = FVector::ZeroVector; // Where the movement model had her one step ago, and how fast she went. World
	FVector BodySpeed = FVector::ZeroVector;
	FVector BehindCm = FVector::ZeroVector; // The hips, of where that puts them
	FVector BehindSpeed = FVector::ZeroVector;
	bool bBodyKnown = false;
	double LowHipsCm = 0.0; // Where the clips have the hips at their lowest
	FSoon ForHips[2];       // Over the time the hips look ahead
	FSoon ForHeel[2];       // And the heel
	FSoon OldForHips[2];    // From the clips that played before these
	FSoon OldForHeel[2];
	double ClipReachCm[2] = {0.0, 0.0}; // From hip to ankle
	double OwnReachCm[2] = {0.0, 0.0};  // From hip to ankle in the clip. Zero where the clip does not know the ground
	double Softness[2] = {0.0, 0.0};    // How much a swinging leg is kept off full stretch
	double TurnRecovery = 0.0;          // The steering request can start or end halfway through a swing
	double RunSwing = 0.0;              // Fade the running arm arc through a change of gait or a pivot
	double PalmTrail[2] = {};           // Degrees of follow-through, filtered across clip keys
	double HangCm[2] = {0.0, 0.0};      // How far it is up over the ground for toes that point down
	double LastReachSq[2] = {};         // Squared distance from hip to ankle on the last solved frame
	double FlatDeg[2] = {};             // Turns a sole down that has to stand while its clip still has it in the air
	double KneeSpeed[2] = {};           // Radians a second, negative as it straightens
	double ToesUpDeg[2] = {0.0, 0.0};   // How far the toe joint has given to lie along the ground
	double ToesUpSpeed[2] = {0.0, 0.0};
	double HeelLean[2] = {0.0, 0.0}; // Degrees added to the clip to keep a foot in reach or flat enough to stand
	double HeelSpeed[2] = {0.0, 0.0};
	double LeadDeg = 0.0; // Of the chest ahead of her hips
	double LookDeg = 0.0; // Of the head alone, on top of that
	FMurimHeroLead ChestLead;
	FMurimHeroLead HeadLead;
	double LeftDeg = 0.0; // Of her turn, one step ago
	double LastFacingDeg = 0.0;
	double LastSharp = 1.0;
	double LevelShare = 0.0; // Of the way back to upright that the head goes
	double LevelSpeed = 0.0;
	double FallNow = 0.0;
	double FallSec = 0.0;
	int32 PosesSeen = 0;
};
